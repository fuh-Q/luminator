from __future__ import annotations

from transmit import Message, RequestedOperation

import math
from typing import Callable, Generator, ParamSpec
P = ParamSpec("P")

def action(f: Callable[P, Message]) -> Callable[P, None]:
    global batch
    def wrapper(*args: P.args, **kwargs: P.kwargs):
        m = f(*args, **kwargs)
        batch.append(m)
    return wrapper

@action
def send_data(offset: int, data: str) -> Message:
    return Message(address=offset, msgtype=0x00, data_raw=data, datalen=len(data)//2)

@action
def report_num_chunks_sent(amount: int) -> Message:
    return Message(address=amount, msgtype=0x01, datalen=0x00)

@action
def hello(addr: int) -> Message:
    return Message(address=addr, msgtype=0x02, data_raw="FF", wait_for_reply=True)

@action
def goodbye(addr: int) -> Message:
    return Message(address=addr, msgtype=0x02, data_raw="55", wait_for_reply=True)

@action
def query_state(addr: int) -> Message:
    return Message(address=addr, msgtype=0x02, data_raw="00", wait_for_reply=True)

@action
def req_operation(addr: int, op: RequestedOperation) -> Message:
    data = hex(op.value)[2:]
    return Message(address=addr, msgtype=0x03, data_raw=data, wait_for_reply=True)

@action
def pixels_complete(addr: int) -> Message:
    return Message(address=addr, msgtype=0x06, data_raw="00")

"""
next steps:

class PixelData:
    ...

you give it the exact screen you want displayed as strings of . and #
e.g
. . . . . .
. # . . # .
. . . . . .
. # . . # .
. # # # # .
. . . . . .

and specify a frame duration, and any frame effects/scroll animations

the class will have a render() method that generates luminator-protocol chunks that would pop up your screen on display
"""

OFF_SYMBOLS = (".",)

class Frame:
    def __init__(self, *, frame_id: int, frame_duration: float, graphic_string: str = ""):
        graphic_string = graphic_string.strip().replace(" ", "")
        gstring_rows = graphic_string.splitlines()
        self.height = len(gstring_rows)
        self.width = len(gstring_rows[0]) if graphic_string else 0

        self.id = frame_id
        self.duration = round(frame_duration, 1)

        gstring_cols = [[] for _ in range(self.width)]
        for x in range(self.width):
            for y in range(self.height):
                gstring_cols[x].append(gstring_rows[y][x])

        self.data = [[False] * self.height for _ in range(self.width)]
        for x in range(self.width):
            for y in range(self.height):
                # alusch's documentation is actually wrong here
                # for some reason the sign reads the y-coordinates counting upwards from the horizontal midpoint (0-7)
                # and then continuing from the bottom back up to the horizontal midpoint (8-15)
                actual_y = 7 - y if y < 8 else 8 + (15 - y)
                self.data[x][actual_y] = gstring_cols[x][y] not in OFF_SYMBOLS

    def set_dimensions(self, *, width: int = 0, height: int = 0):
        self.width = width or self.width
        self.height = height or self.height

    def set_pixel(self, *, x: int, y: int, value: bool):
        self.data[x][y] = value

    def stream_data_chunks(self) -> Generator[Message, None, None]:
        data_flattened = ""
        for x in range(self.width):
            for y in range(self.height):
                data_flattened += str(int(self.data[x][y]))

        data_hex = "{:0{}X}".format(int(data_flattened, 2), len(data_flattened) // 4)

        offset = 0
        num_chunks = math.ceil((8 + len(data_hex)) / 32)
        for i in range(num_chunks):
            cut = data_hex[:24] if i == 0 else data_hex[:32]
            data_hex = data_hex[24:] if i == 0 else data_hex[32:]

            chunk = ""
            if i == 0:  # add the 4-byte header
                # we're just gonna hardcode the 3rd and 4th bytes to 0x00
                # 3rd byte controls effect (sparkle, scroll) which i don't really care about lol
                # 4th byte controls "sign attribute number" which does nothing afaict :/
                duration = hex(int(str(self.duration).replace(".", "")))[2:].zfill(2)
                chunk += f"{hex(self.id)[2:].zfill(2)}{duration}0000"

            chunk += cut
            if len(chunk) != 32:  # we've reached the last chunk, need to add padding with 0xFF
                chunk += (32 - len(chunk)) * "F"

            yield Message(address=offset, msgtype=0x00, datalen=0x10, data_raw=chunk)

            offset += 16

batch = []

s = """
..........................................#########.............................................................................................................
..........................................#########.............................................................................................................
..........................................##.....##.............................................................................................................
................................................##..............................................................................................................
................................................##..............................................................................................................
...............................................##...............................................................................................................
...............................................##...............................................................................................................
..............................................##................................................................................................................
..............................................##................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
.............................................##.................................................................................................................
"""

# <--- code below --->

req_operation(8, RequestedOperation.RECV_PIXELS)
query_state(8)
original_count = len(batch)
batch.extend(Frame(frame_id=1, frame_duration=1.6, graphic_string=s).stream_data_chunks())
# print(len(batch) - original_count)
report_num_chunks_sent(len(batch) - original_count)
query_state(8)
pixels_complete(8)
for m in batch:
    print(repr(m))

"""
:     10     0000     00  01100000   000000000000000000000000     DF
:     10     0010     00     0000000000001C000400040004000400     B4
:     10     0020     00     0400040004000400040004005F800000     D9
:     10     0030     00     00000000000000000000000000000000     C0
:     10     0040     00     00000000000000000000000000000000     B0
:     10     0050     00     00000000000000000000000000000000     A0
:     10     0060     00     00000000000000000000000000000000     90
:     10     0070     00     00000000000000000000000000000000     80
:     10     0080     00     00000000000000000000000000000000     70
:     10     0090     00     00000000000000000000000000000000     60
:     10     00A0     00     00000000000000000000000000000000     50
:     10     00B0     00     00000000000000000000000000000000     40
:     10     00C0     00     00000000000000000000000000000000     30
:     10     00D0     00     00000000000000000000000000000000     20
:     10     00E0     00     00000000000000000000000000000000     10
:     10     00F0     00     00000000000000000000000000000000     00
:     10     0100     00     00000000000000000000000000000000     EF
:     10     0110     00     00000000000000000000000000000000     DF
:     10     0120     00     00000000000000000000000000000000     CF
:     10     0130     00     00000000000000000000000000000000     BF
:     10     0140     00     00000000FFFFFFFFFFFFFFFFFFFFFFFF     BB
"""
