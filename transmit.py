# transmission
from __future__ import annotations

import importlib
import sys
from dataclasses import dataclass
from enum import Enum

import serial

dry_run = len(sys.argv) > 1 and sys.argv[1] == "--dry-run"

@dataclass
class Message:
    datalen: str
    address: str
    msgtype: str
    data: str

    def __init__(self, *, address: int, msgtype: int, data_raw: str = "", datalen: int = 0x01, wait_for_reply: bool = False):
        self.datalen = hex(datalen)[2:].zfill(2)
        self.address = hex(address)[2:].zfill(4)
        self.msgtype = hex(msgtype)[2:].zfill(2)
        self.data = data_raw.zfill(datalen * 2)

        self.wait_reply = wait_for_reply

    def __repr__(self):
        return f":{self.datalen}{self.address}{self.msgtype}{self.data}{self.checksum}\r\n".upper()

    @property
    def checksum(self) -> str:
        lrc = 0
        bs = []
        bs.append(self.datalen)
        bs.append(self.address[:2])
        bs.append(self.address[2:])
        bs.append(self.msgtype)
        bs.extend(self.data[k:k+2] for k in range(0, len(self.data), 2))

        # longitudinal redundancy check
        for b in bs:
            lrc = (lrc + int(b, 16)) & 0xFF
        lrc = ((lrc ^ 0xFF) + 1) & 0xFF

        return hex(lrc)[2:].zfill(2)

class RequestedOperation(Enum):
    RECV_CONFIG = 0xA1
    RECV_PIXELS = 0xA2
    SHOW_LOADED_PAGE = 0xA9
    LOAD_NEXT_PAGE = 0xAA
    START_RESET = 0xA6
    FINISH_RESET = 0xA7

def main():
    if not dry_run:
        try:
            ser = serial.Serial("/dev/ttyUSB0", baudrate=19200, timeout=1)
        except serial.SerialException as e:
            print(f"error on open: {e}")

    m = Message(datalen=0x01, address=0x0008, msgtype=0x02, data_raw="00")
    print(m.checksum)

    mod = importlib.import_module("message_queue")
    while True:
        input("------------------")

        mod = importlib.reload(mod)
        messages: list[Message] = mod.batch
        for m in messages:
            if dry_run:
                print(f"--> {repr(m)}")
            else:
                ser.write(repr(m).encode())
                ser.flush()

            if m.wait_reply:
                if dry_run:
                    print("REPLY")
                else:
                    print(f"<-- {ser.readline()}")

if __name__ == "__main__":
    main()
