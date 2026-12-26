"""Upload diagnostics by USB and poll over USB or Wi-Fi from a worker thread."""

from contextlib import suppress
from ipaddress import IPv4Address
import json
from pathlib import Path
from queue import Empty
from secrets import token_bytes
import socket
from time import monotonic, sleep

from board.wifi_wire import AuthenticatedLink, WIFI_PORT
from windows_serial import SerialPort


BOARD_DIR = Path(__file__).resolve().with_name("board")
RAW_BANNER = b"raw REPL; CTRL-B to exit\r\n>"
FRAME = "ALVIK_DEBUG "
SERVO_CHANNELS = ("servo_A", "servo_B")
WHEEL_LIMIT_SECONDS = 10
SAMPLE_INTERVAL = 0.1


class BoardError(RuntimeError):
    """MicroPython returned a complete response containing an error."""


class RawRepl:
    def __init__(self, port):
        self.serial = SerialPort(port)
        self.buffer = bytearray()
        self.at_prompt = False
        self.paste_supported = True
        try:
            self.serial.write(b"\r\x03\x03")
            self.serial.discard_input()
            self.serial.write(b"\r\x01")
            self.read_until(RAW_BANNER, monotonic() + 4)
            # An interrupted session's wheel watchdog must expire before a soft reset can clear it.
            sleep(1.5)
            self.serial.write(b"\x04")
            self.read_until(b"soft reboot\r\n", monotonic() + 4)
            self.read_until(RAW_BANNER, monotonic() + 4)
            self.at_prompt = True
        except BaseException:
            self.close()
            raise

    def fill(self, deadline):
        if monotonic() >= deadline:
            raise TimeoutError("MicroPython did not respond in time")
        self.buffer.extend(self.serial.read())
        if len(self.buffer) > 65536:
            raise RuntimeError("Unexpected output from the MicroPython REPL")

    def read_until(self, marker, deadline):
        while (position := self.buffer.find(marker)) == -1:
            self.fill(deadline)
        result = bytes(self.buffer[:position])
        del self.buffer[:position + len(marker)]
        return result

    def read_exact(self, size, deadline):
        while len(self.buffer) < size:
            self.fill(deadline)
        result = bytes(self.buffer[:size])
        del self.buffer[:size]
        return result

    def send_code(self, code, deadline):
        if self.paste_supported:
            self.serial.write(b"\x05A\x01")
            reply = self.read_exact(2, deadline)
            if reply == b"R\x01":
                self.send_paste(code, deadline)
                return
            if reply == b"ra":
                self.read_until(RAW_BANNER[2:], deadline)
            elif reply != b"R\x00":
                raise RuntimeError("Invalid MicroPython raw-paste handshake")
            self.paste_supported = False

        # Older MicroPython builds accept plain raw REPL in paced chunks.
        for offset in range(0, len(code), 128):
            if monotonic() >= deadline:
                raise TimeoutError("Uploading diagnostic code timed out")
            self.serial.write(code[offset:offset + 128])
            sleep(0.01)
        self.serial.write(b"\x04")
        if self.read_exact(2, deadline) != b"OK":
            raise RuntimeError("MicroPython did not acknowledge the command")

    def send_paste(self, code, deadline):
        window = int.from_bytes(self.read_exact(2, deadline), "little")
        if not window:
            raise RuntimeError("Invalid MicroPython raw-paste window")
        remaining = window
        offset = 0
        while offset < len(code):
            if not remaining:
                signal = self.read_exact(1, deadline)
                if signal == b"\x04":
                    self.serial.write(b"\x04")
                    return
                if signal != b"\x01":
                    raise RuntimeError("Invalid MicroPython raw-paste response")
                remaining = window
            size = min(remaining, len(code) - offset, 512)
            if monotonic() >= deadline:
                raise TimeoutError("Uploading diagnostic code timed out")
            self.serial.write(code[offset:offset + size])
            offset += size
            remaining -= size
        self.serial.write(b"\x04")
        self.read_until(b"\x04", deadline)

    def execute(self, source, timeout=5):
        deadline = monotonic() + timeout
        self.launch(source, deadline)
        stdout = self.read_until(b"\x04", deadline)
        stderr = self.read_until(b"\x04", deadline)
        if self.read_exact(1, deadline) != b">":
            raise RuntimeError("Expected a MicroPython raw REPL prompt")
        self.at_prompt = True
        if stderr:
            raise BoardError(stderr.decode("utf-8", errors="replace").strip())
        for line in stdout.decode("utf-8", errors="replace").splitlines():
            if line.startswith(FRAME):
                reply = json.loads(line[len(FRAME):])
                if isinstance(reply, dict):
                    return reply
        raise BoardError("MicroPython returned no diagnostic data")

    def launch(self, source, deadline):
        if not self.at_prompt:
            raise RuntimeError("MicroPython raw REPL is out of sync")
        self.at_prompt = False
        self.send_code(source.encode("utf-8"), deadline)

    def command(self, action, value):
        return self.execute(f"emit(run_command({action!r}, {value!r}))")

    def close(self):
        try:
            with suppress(OSError):
                if not self.at_prompt:
                    self.serial.write(b"\x03")
                self.serial.write(b"\r\x02")
        finally:
            self.serial.close()


class WifiConnection:
    def __init__(self, link, key):
        self.link = link
        self.channel = AuthenticatedLink(link, key)

    def command(self, action, value):
        self.channel.send([action, value])
        reply = self.channel.receive()
        if not isinstance(reply, dict):
            raise BoardError("Invalid Wi-Fi diagnostic response")
        if "error" in reply:
            raise BoardError(reply["error"])
        if not isinstance(reply.get("result"), dict):
            raise BoardError("Missing Wi-Fi diagnostic data")
        return reply["result"]

    def close(self):
        self.link.close()


def start_wifi(board, credentials, stop):
    for filename in ("wifi_wire.py", "wifi_service.py"):
        source = (BOARD_DIR / filename).read_text(encoding="utf-8")
        board.execute(source + "\nemit({})")
    ssid, password = (value.encode("utf-8") for value in credentials)
    result = board.execute(f"emit(prepare_wifi({ssid!r}.decode(), {password!r}.decode()))", timeout=22)
    if stop.is_set():
        return None, None
    address = str(IPv4Address(result["address"]))
    key = token_bytes(32)
    board.launch(f"serve_wifi({address!r}, {key!r})", monotonic() + 5)
    deadline = monotonic() + 5
    while True:
        try:
            link = socket.create_connection((address, WIFI_PORT), timeout=1)
            break
        except OSError:
            if stop.is_set() or monotonic() >= deadline:
                raise
            sleep(0.1)
    try:
        link.settimeout(4)
        wifi = WifiConnection(link, key)
        info = wifi.command("ready", None)
    except BaseException:
        link.close()
        raise
    info["wifi_address"] = address
    # Sending Ctrl-C or leaving the raw REPL would interrupt the foreground service.
    board.serial.close()
    return wifi, info


def run_session(port, requests, messages, stop, credentials=None):
    """Keep both transports and all board I/O on one background thread."""
    board = None
    ready = False
    driver_loaded = False
    wifi_setup = False
    wheel_running = False
    try:
        board = RawRepl(port)
        if stop.is_set():
            return
        info = board.execute((BOARD_DIR / "board_probe.py").read_text(encoding="utf-8"), timeout=15)
        ready = True
        if credentials is not None:
            if stop.is_set():
                return
            wifi_setup = True
            driver = (BOARD_DIR / "vl53l0x.py").read_text(encoding="utf-8")
            board.execute(driver + "\nemit({})", timeout=10)
            driver_loaded = True
            wifi, wifi_info = start_wifi(board, credentials, stop)
            if wifi is None:
                return
            board, info = wifi, wifi_info
            credentials = None
        messages.put(("ready", info))
        next_sample = monotonic() + SAMPLE_INTERVAL
        while not stop.is_set():
            if monotonic() >= next_sample:
                sample = board.command("sample", wheel_running)
                messages.put(("sample", sample))
                if wheel_running and sample["wheel"] != "wheel_running":
                    wheel_running = False
                    messages.put(("wheel_ended", sample["wheel"]))
                next_sample = monotonic() + SAMPLE_INTERVAL
            try:
                action, value = requests.get(timeout=max(0, next_sample - monotonic()))
            except Empty:
                continue
            if stop.is_set():
                break
            if action == "servo":
                name, target = value
                valid_target = target is None or (type(target) is int and 0 <= target <= 180)
                if name in SERVO_CHANNELS and valid_target and info["capabilities"].get(name):
                    result = board.command("servo", (name, target))
                else:
                    result = {"test": "test_unavailable"}
                messages.put(("servo", result))
            elif action == "wheels":
                if info["capabilities"].get("wheel"):
                    status = board.command("wheels", value)["wheel"]
                else:
                    status = "test_unavailable"
                wheel_running = status == "wheel_running"
                messages.put(("wheel", status))
            elif action == "led":
                side, rgb = value
                valid = (side in ("left", "right") and len(rgb) == 3
                         and all(type(channel) is int and channel in (0, 1) for channel in rgb))
                if valid and not wheel_running and info["capabilities"].get(f"led_{side}"):
                    status = board.command("led", (side, rgb))["led"]
                else:
                    status = "test_unavailable"
                messages.put(("led", status))
            elif action == "external":
                if value != "off" and not driver_loaded:
                    driver = (BOARD_DIR / "vl53l0x.py").read_text(encoding="utf-8")
                    board.execute(driver + "\nemit({})", timeout=10)
                    driver_loaded = True
                result = board.command("external", value)
                messages.put(("external", result))
    except (OSError, RuntimeError, ValueError) as error:
        error_key = "wifi_error" if wifi_setup else "usb_error"
        if isinstance(error, TimeoutError) and (not wifi_setup or isinstance(board, WifiConnection)):
            error_key = "timeout"
        messages.put(("error", (error_key, str(error))))
    finally:
        try:
            if board is not None:
                if isinstance(board, WifiConnection):
                    with suppress(OSError, RuntimeError, ValueError):
                        board.command("close", None)
                elif ready and board.at_prompt:
                    with suppress(OSError, RuntimeError, ValueError):
                        board.execute("emit(stop_robot())", timeout=3)
                    if wifi_setup:
                        with suppress(OSError, RuntimeError, ValueError):
                            board.execute("stop_wifi(); emit({})", timeout=3)
                board.close()
        finally:
            messages.put(("closed", None))
