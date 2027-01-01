"""Streams frames to WLED over DDP and sets power and brightness over its JSON API."""
import json
import socket
import struct
import time

from .sources import request

CHUNK = 1440  # bytes per packet: 480 RGB pixels


def packets(rgb):
    for start in range(0, len(rgb), CHUNK):
        chunk = rgb[start:start + CHUNK]
        flags = 0x41 if start + CHUNK >= len(rgb) else 0x40  # last packet shows the frame
        yield struct.pack(">BBBBIH", flags, 0, 0x0B, 1, start, len(chunk)) + chunk


class Wled:
    def __init__(self, host):
        self.host = host
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def frame(self, img):
        for p in packets(img.tobytes()):
            self.sock.sendto(p, (self.host.split(":")[0], 4048))
            time.sleep(0.002)  # the ESP32 drops packets sent in one burst

    def brightness(self, value):
        body = {"on": True, "bri": value} if value else {"on": False}
        request(f"http://{self.host}/json/state", body, timeout=3)

    def uptime(self):
        return json.loads(request(f"http://{self.host}/json/info", timeout=3))["uptime"]
