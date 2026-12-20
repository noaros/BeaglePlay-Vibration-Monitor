#!/usr/bin/env python3
"""Copy a text file (a script) from the PC to the board over the serial console.

    serial_put.py <local file> <file on board> [port]

The board must be logged in at a shell prompt, and nothing else may write to
the serial port meanwhile. The file goes as a heredoc. Tabs are turned into
spaces first: typed tabs set off the board shell's tab completion and garble
the file, and the board has no base64 to send it encoded. So only for text
where tabs are just indentation. Check with md5sum against `expand -t 4`.
"""
import sys
import time

import serial

src, dst = sys.argv[1], sys.argv[2]
port = sys.argv[3] if len(sys.argv) > 3 else '/dev/ttyUSB0'

s = serial.Serial(port, 115200, timeout=0.2)
s.write(f"cat > {dst} <<'__EOF__'\n".encode())
time.sleep(0.3)
for line in open(src):
    s.write(line.expandtabs(4).encode())
    s.flush()
    time.sleep(0.03)
s.write(b'__EOF__\n')
s.flush()
