#!/usr/bin/env python3
"""Run a command on the board over the serial console and save its output.

    serial_run.py <outfile> <max seconds> <command ...> [--port /dev/ttyUSB0]

The board must be logged in at a shell prompt, and nothing else may hold the
serial port meanwhile. Sends the command, then writes every line it prints to
<outfile> (carriage returns removed, the echoed command line included) and to
stdout as it arrives, until the shell prompt comes back or <max seconds>
pass. Made for the live runs of the board program, for example

    serial_run.py data/live/s68-normal.txt 330 vibmon -v -w 0 -n 60

Lines reach the file as they arrive, so another process can watch it (for
the first "fan off" line, say) while the run goes on.
"""
import sys
import time

import serial

args = sys.argv[1:]
port = '/dev/ttyUSB0'
if '--port' in args:
    i = args.index('--port')
    port = args[i + 1]
    del args[i:i + 2]
if len(args) < 3:
    sys.exit(__doc__)
out, limit, cmd = args[0], float(args[1]), ' '.join(args[2:])

PROMPT = b'root@beagleplay-ti:~# '
s = serial.Serial(port, 115200, timeout=0.5)
s.reset_input_buffer()
s.write(cmd.encode() + b'\n')
end = time.time() + limit
buf = b''
started = False
with open(out, 'w') as f:
    while time.time() < end:
        buf += s.read(4096)
        while b'\n' in buf:
            line, buf = buf.split(b'\n', 1)
            text = line.replace(b'\r', b'').decode(errors='replace')
            started = True
            f.write(text + '\n')
            f.flush()
            print(text, flush=True)
        # The prompt has no newline after it: it is the output's end.
        if started and buf.endswith(PROMPT):
            break
    else:
        print(f'serial_run: stopped after {limit:g} s without the prompt',
              file=sys.stderr)
        sys.exit(1)
