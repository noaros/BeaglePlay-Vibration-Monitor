#!/usr/bin/env python3
"""Copy a file from the board to the PC over the serial console.

    serial_fetch.py <file on board> <local file> [port]

The board (logged in, at a shell prompt) prints the file with busybox
`od -v -x` between two markers; this script rebuilds the bytes and checks
them against the board's md5sum. Needs no tools on the board beyond busybox,
and nothing else may hold the serial port meanwhile.

Speed: measured 288,000 bytes (30 s of 3-axis data at 1600 Hz) in 116 s, so
about 4 minutes per minute recorded (od -x text is about 4x the file size).
"""
import hashlib
import sys
import time

import serial

src, dst = sys.argv[1], sys.argv[2]
port = sys.argv[3] if len(sys.argv) > 3 else '/dev/ttyUSB0'

s = serial.Serial(port, 115200, timeout=1)
s.reset_input_buffer()
# The markers are split with "" so the echoed command line doesn't match.
cmd = (f'echo ==FET""CH-BEGIN==; od -v -x {src}; echo ==FET""CH-MD5==; '
       f'md5sum {src}; echo ==FET""CH-END==\n')
s.write(cmd.encode())

buf = b''
t0 = time.time()
last = t0
while b'==FETCH-END==' not in buf:
    chunk = s.read(65536)
    if chunk:
        buf += chunk
        last = time.time()
    elif time.time() - last > 20:
        sys.exit('timed out waiting for the board')
    if chunk and len(buf) // 262144 != (len(buf) - len(chunk)) // 262144:
        print(f'  {len(buf) // 1024} KB of text so far', file=sys.stderr)
text = buf.decode(errors='replace').replace('\r', '')

body = text.split('==FETCH-BEGIN==\n', 1)[1].split('==FETCH-MD5==', 1)[0]
md5_board = text.split('==FETCH-MD5==\n', 1)[1].split()[0]

# od -x prints offset (octal), then 16-bit words in the board's
# little-endian order; the last line is the offset alone (the file size).
# A last word of an odd-sized file is padded, so trim to the final offset.
out = bytearray()
size = None
for line in body.splitlines():
    f = line.split()
    if not f:
        continue
    if len(f) == 1:
        size = int(f[0], 8)
        continue
    for w in f[1:]:
        out += int(w, 16).to_bytes(2, 'little')
if size is not None:
    out = out[:size]

md5_local = hashlib.md5(out).hexdigest()
open(dst, 'wb').write(out)
dt = time.time() - t0
print(f'{dst}: {len(out)} bytes in {dt:.0f} s, md5 {md5_local}, '
      f'board {md5_board}: {"OK" if md5_local == md5_board else "MISMATCH"}')
sys.exit(0 if md5_local == md5_board else 1)
