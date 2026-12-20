#!/bin/sh
# record.sh seconds label [watermark]
#
# Record accel X, Y, Z at 1600 Hz from the BMI160's hardware FIFO (no
# trigger) into ~/rec/<label>.bin, and write ~/rec/<label>.txt with what is
# needed to read it back.
#
# The .bin holds raw IIO scans: 6 bytes per sample, X, Y, Z as signed 16-bit
# little-endian. No timestamps: in FIFO mode the samples come at the sensor's
# fixed rate with no gaps unless the FIFO overflows, which the driver logs
# (counted in the .txt as overflow_warnings, which must be 0). The sensor's
# real rate is about 1617.8 Hz (LOG.md S33), not exactly 1600 Hz.
#
# seconds:   length at the nominal 1600 Hz (default 10)
# label:     file name (default rec)
# watermark: FIFO frames per interrupt (default 64)

S=${1:-10}
L=${2:-rec}
WM=${3:-64}
D=/sys/bus/iio/devices/iio:device0
OUT=~/rec
mkdir -p $OUT

echo 0 > $D/buffer/enable 2>/dev/null
for c in x y z; do
    echo 1 > $D/scan_elements/in_accel_${c}_en
    echo 0 > $D/scan_elements/in_anglvel_${c}_en
done
echo 0 > $D/scan_elements/in_timestamp_en
echo 1600 > $D/in_accel_sampling_frequency
echo 4096 > $D/buffer/length
echo > $D/trigger/current_trigger
echo $WM > $D/buffer/watermark

N=$((S * 1600))
OV0=$(dmesg | grep -c 'FIFO overflow')
START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo 1 > $D/buffer/enable
dd if=/dev/iio:device0 of=$OUT/$L.bin bs=6 count=$N 2>/dev/null
echo 0 > $D/buffer/enable
OV=$(($(dmesg | grep -c 'FIFO overflow') - OV0))

{
    echo "label=$L"
    echo "start_utc=$START (board clock, not set)"
    echo "samples=$N"
    echo "format=s16le x y z, 6 bytes per sample"
    echo "odr_nominal_hz=1600"
    echo "accel_scale_m_s2=$(cat $D/in_accel_scale)"
    echo "hwfifo_watermark=$(cat $D/buffer/hwfifo_watermark)"
    echo "overflow_warnings=$OV"
} > $OUT/$L.txt

cat $OUT/$L.txt
ls -l $OUT/$L.bin
md5sum $OUT/$L.bin
