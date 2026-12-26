"""Session-only diagnostic service uploaded over the Nano ESP32 USB REPL."""

import network
import socket


def prepare_wifi(ssid, password):
    station = network.WLAN(network.STA_IF)
    station.active(True)
    try:
        if station.isconnected():
            station.disconnect()
        station.connect(ssid, password)
        start = ticks_ms()
        while not station.isconnected():
            if ticks_diff(ticks_ms(), start) >= 15000:
                raise RuntimeError("Wi-Fi join timed out (status {}).".format(station.status()))
            sleep_ms(100)
        return {"address": station.ifconfig()[0]}
    except BaseException:
        station.active(False)
        raise


def stop_wifi():
    network.WLAN(network.STA_IF).active(False)


def serve_wifi(address, key):
    listener = None
    client = None
    try:
        listener = socket.socket()
        listener.bind(socket.getaddrinfo(address, WIFI_PORT)[0][-1])
        listener.listen(1)
        listener.settimeout(8)
        client, _ = listener.accept()
        client.settimeout(3)
        channel = AuthenticatedLink(client, key)
        if channel.receive() != ["ready", None]:
            raise ValueError("Invalid Alvik Debug handshake.")
        channel.send({"result": ready_report(robot)})
        while robot.is_on():
            action, value = channel.receive()
            if action == "close":
                channel.send({"result": wheel_run.stop()})
                return
            try:
                reply = {"result": run_command(action, value)}
            except Exception as error:
                reply = {"error": str(error) or type(error).__name__}
            channel.send(reply)
    finally:
        try:
            stop_robot()
        finally:
            if client is not None:
                client.close()
            if listener is not None:
                listener.close()
            stop_wifi()
