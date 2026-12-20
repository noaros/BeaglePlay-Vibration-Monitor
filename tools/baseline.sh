#!/bin/sh
# baseline.sh [count] [label] [load] [mode] [watermark]
#
# Stream accel X, Y, Z through the IIO buffer at 1600 Hz and report the
# spacing of the
# sample timestamps: mean period, spread, extremes, gaps (missed samples) and
# how many interrupts arrived compared with samples read. lost counts samples
# missing from long gaps; lost_by_span compares the samples received with the
# number the time span should hold, which a late-then-early pair can't fool.
#
# count: samples to read (default 16000, 10 s at 1600 Hz)
# label: free text echoed in the result line
# load:  number of busy-loop processes to run meanwhile (default 0)
# mode:  trigger (default) or fifo
# watermark: FIFO mode only, frames per watermark interrupt (default 64)
#
# trigger: the BMI160's data-ready trigger, one interrupt per sample.
# Timestamps are taken in the interrupt handler, on the monotonic clock, so
# they show when each data-ready interrupt was handled. The thread that reads
# each sample over SPI is irq/NNN-bmi160_consumer0 (SCHED_FIFO).
#
# fifo: no trigger; the driver uses the chip's FIFO and reads it in one burst
# per watermark interrupt, in the interrupt thread irq/NNN-bmi160. Timestamps
# are the driver's estimate of each frame's time, so their spread says little,
# but frames the chip drops on overflow leave gaps, counted as lost. Also
# reports the driver's FIFO overflow warnings from the kernel log.
#
# Also reports the CPU time of that interrupt thread, and the share of all
# CPU time not idle during the run (from /proc/stat).

N=${1:-16000}
LABEL=${2:-run}
LOAD=${3:-0}
MODE=${4:-trigger}
WM=${5:-64}
D=/sys/bus/iio/devices/iio:device0

echo 0 > $D/buffer/enable 2>/dev/null
echo monotonic > $D/current_timestamp_clock
for c in x y z; do echo 1 > $D/scan_elements/in_accel_${c}_en; done
echo 1 > $D/scan_elements/in_timestamp_en
echo 1600 > $D/in_accel_sampling_frequency
# A deep kernel buffer, so a slow reader can't be the cause of lost samples.
echo 4096 > $D/buffer/length
if [ "$MODE" = fifo ]; then
	echo > $D/trigger/current_trigger
	echo $WM > $D/buffer/watermark
	THREAD='irq/*-bmi160'
else
	cat /sys/bus/iio/devices/trigger0/name > $D/trigger/current_trigger
	echo 1 > $D/buffer/watermark
	WM=0
	THREAD='irq/*bmi160_consumer*'
fi
OV0=$(dmesg | grep -c 'FIFO overflow')

PIDS=""
i=0
while [ $i -lt $LOAD ]; do
	(while :; do :; done) &
	PIDS="$PIDS $!"
	i=$((i + 1))
done

irq() { awk '/bmi160/ { s = 0; for (i = 2; i <= 5; i++) s += $i; print s }' /proc/interrupts; }
# CPU ticks (USER_HZ) of a thread: utime + stime.
ticks() { awk '{ print $14 + $15 }' /proc/$1/stat; }
# All CPU ticks, and the idle + iowait part, from the first line of /proc/stat.
cpu() { awk '/^cpu / { t = 0; for (i = 2; i <= NF; i++) t += $i; print t, $5 + $6 }' /proc/stat; }

I0=$(irq)
echo 1 > $D/buffer/enable
TP=""
for d in /proc/[0-9]*; do
	case "$(cat $d/comm 2>/dev/null)" in $THREAD) TP=${d#/proc/} ;; esac
done
T0=$(ticks $TP); C0=$(cpu)
dd if=/dev/iio:device0 of=/tmp/b bs=16 count=$N 2>/dev/null
T1=$(ticks $TP); C1=$(cpu)
echo 0 > $D/buffer/enable
I1=$(irq)
[ "$MODE" = fifo ] && echo "hwfifo_watermark=$(cat $D/buffer/hwfifo_watermark) overflow_warnings=$(($(dmesg | grep -c 'FIFO overflow') - OV0))"
THR=$((T1 - T0))
set -- $C0; CT0=$1; CI0=$2
set -- $C1; CT1=$1; CI1=$2
BUSY=$(awk -v t=$((CT1 - CT0)) -v i=$((CI1 - CI0)) 'BEGIN { printf "%.1f", 100 * (t - i) / t }')
[ -n "$PIDS" ] && kill $PIDS

od -v -d /tmp/b | awk -v label="$LABEL" -v load="$LOAD" -v mode=$MODE -v wm=$WM -v irqs=$((I1 - I0)) -v thr=$THR -v busy=$BUSY '
NF == 9 {
	t = $6 + $7 * 65536 + $8 * 4294967296 + $9 * 281474976710656
	n++
	if (n == 1) t0 = t; else { d[n] = (t - p) / 1000; s1 += d[n] }
	p = t
}
END {
	m1 = s1 / (n - 1)
	# Nominal period: mean of the intervals that are not gaps.
	for (i = 2; i <= n; i++) if (d[i] < 1.5 * m1) { s += d[i]; ss += d[i] * d[i]; k++ }
	per = s / k; sd = sqrt(ss / k - per * per)
	mn = 1e9; mx = 0
	for (i = 2; i <= n; i++) {
		if (d[i] < mn) mn = d[i]
		if (d[i] > mx) mx = d[i]
		if (d[i] > 1.5 * per) { gaps++; lost += int(d[i] / per + 0.5) - 1 }
		dev = d[i] - per; if (dev < 0) dev = -dev
		if (dev > 50) o50++
		if (dev > 100) o100++
		if (dev > 250) o250++
	}
	printf "BASELINE label=%s mode=%s wm=%d load=%d samples=%d span_s=%.3f rate_hz=%.1f period_us=%.2f sd_us=%.2f min_us=%.1f max_us=%.1f gaps=%d lost=%d lost_by_span=%d dev_gt50us=%d dev_gt100us=%d dev_gt250us=%d irqs=%d irq_thread_cpu_pct=%.2f irq_thread_us_per_sample=%.1f system_busy_pct=%s\n",
		label, mode, wm, load, n, (p - t0) / 1e9, 1e6 / per, per, sd, mn, mx, gaps + 0, lost + 0, int((p - t0) / 1000 / per + 0.5) + 1 - n, o50 + 0, o100 + 0, o250 + 0, irqs,
		100 * thr / 100 / ((p - t0) / 1e9), thr * 10000 / n, busy
}'
