import serial

ser = serial.Serial('/dev/ttyUSB0', 19200, timeout=1)

while True:
    message = ser.readline()
    if message:
        print(message.hex(' '), " | ", repr(message.decode('ascii', errors='replace')))
