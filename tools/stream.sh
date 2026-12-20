#!/bin/sh
# stream.sh [rate] [count]: stream accel X,Y,Z via the INT1 trigger, report how many samples look like the sensor at rest.
D=/sys/bus/iio/devices/iio:device0
echo 0 > $D/buffer/enable 2>/dev/null
for c in x y z; do echo 1 > $D/scan_elements/in_accel_${c}_en; done
echo 1 > $D/scan_elements/in_timestamp_en
cat /sys/bus/iio/devices/trigger0/name > $D/trigger/current_trigger
echo ${1:-1600} > $D/in_accel_sampling_frequency
echo 1 > $D/buffer/enable
dd if=/dev/iio:device0 of=/tmp/s bs=16 count=${2:-3200} 2>/dev/null
echo 0 > $D/buffer/enable
od -v -d /tmp/s | awk 'NF==9 { for (i = 2; i <= 4; i++) { v[i] = $i; if (v[i] > 32767) v[i] -= 65536 }
  n++; if (v[2] > -1500 && v[2] < 1500 && v[3] > -500 && v[3] < 2500 && v[4] > 15000 && v[4] < 18000) ok++
  if (n <= 3) print "  " v[2], v[3], v[4] }
  END { print "RESULT samples=" n " ok=" ok+0 }'
