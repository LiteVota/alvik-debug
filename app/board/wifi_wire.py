"""Authenticated, length-prefixed JSON shared by CPython and MicroPython."""

import hashlib
import json


WIFI_PORT = 19727
MAX_PAYLOAD = 8192
TAG_SIZE = 32


def read_exact(link, size):
    data = bytearray()
    while len(data) < size:
        part = link.recv(size - len(data))
        if not part:
            raise OSError("The Alvik Wi-Fi connection closed.")
        data.extend(part)
    return bytes(data)


class AuthenticatedLink:
    def __init__(self, link, key):
        self.link = link
        self.sequence = 0
        padded_key = key + bytes(64 - len(key))
        self.inner = bytes(value ^ 0x36 for value in padded_key)
        self.outer = bytes(value ^ 0x5C for value in padded_key)

    def tag(self, payload):
        # HMAC-SHA256. The sequence binds each message to its place in this session.
        counter = self.sequence.to_bytes(4, "big")
        digest = hashlib.sha256(self.inner + counter + payload).digest()
        return hashlib.sha256(self.outer + digest).digest()

    def send(self, value):
        payload = json.dumps(value).encode("utf-8")
        if len(payload) > MAX_PAYLOAD:
            raise ValueError("Wi-Fi diagnostic message is too large.")
        frame = len(payload).to_bytes(2, "big") + self.tag(payload) + payload
        remaining = memoryview(frame)
        while remaining:
            written = self.link.send(remaining)
            if not written:
                raise OSError("The Alvik Wi-Fi connection closed during a write.")
            remaining = remaining[written:]
        self.sequence += 1

    def receive(self):
        size = int.from_bytes(read_exact(self.link, 2), "big")
        if not 0 < size <= MAX_PAYLOAD:
            raise ValueError("Invalid Wi-Fi message size.")
        tag = read_exact(self.link, TAG_SIZE)
        payload = read_exact(self.link, size)
        mismatch = 0
        for expected, actual in zip(self.tag(payload), tag):
            mismatch |= expected ^ actual
        if mismatch:
            raise ValueError("Wi-Fi message authentication failed.")
        self.sequence += 1
        return json.loads(payload.decode("utf-8"))
