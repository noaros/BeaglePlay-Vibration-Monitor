# BeaglePlay-Vibration-Monitor

An edge AI vibration monitor on a BeaglePlay (TI AM625) running a minimal custom Yocto Linux image. A BMI160 accelerometer on the mikroBUS header, described by a device-tree overlay, is read at 1600 Hz through the mainline `bmi160` IIO driver, extended here with the hardware FIFO support it lacks (a watermark interrupt instead of one interrupt per sample), carried as a patch to TI's 6.12 kernel. An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime's C API and detects two faults on a small USB fan: blade rub (a strip of zip tie slid through the guard into the blades' path) and a blocked intake (part of an index card taped over it). It is compared against a threshold on the vibration peak at the fan's rotation frequency, which, like the model, uses only normal data.

The full record of what was done, measured and went wrong is in [LOG.md](LOG.md) (steps S1–S68, problems P1–P33); the step numbers below point into it. For a shorter, high-level version of the same story, read [LOG-SUMMARY.md](LOG-SUMMARY.md) first.

## Results

All on one fan, one sensor mount and one board. Detection is counted per 5 s window.

**Detection, live on the board** (S62–S66, and S68 on another day; outputs in [`data/live/`](data/live/)):

| State | Windows flagged by the model | Rotation-peak baseline |
|---|---|---|
| Blade rub | **12/12** (scores 40–85; threshold 0.467) | 0/12 |
| Blade rub, another day | **12/12** (scores 70–135) | 0/12 |
| Blocked intake | **12/12** (scores 0.49–1.00) | 0/12 |
| Blocked intake, another day | **12/12** (scores 1.05–1.98) | 0/12 |
| Normal, 60 min run | **3/720 (0.42%)**, 0 alarms | 0/720 |
| Normal, four 6 min runs, settled windows | 4/171, 0 alarms | 0/171 |
| Normal, another day, after hours off (cold start, 5 min, after the faults) | 1/104, 0 alarms | 0/104 |

The board program raises an alarm after 3 flagged windows in a row (15 s); both faults reached it at 15 s on both days, and normal running never did. The model's scores on recordings match between the PC and the board to three decimals (S61, S64).

**Detection on recorded test data, PC** (S58; windows the model never saw in training):

| Test set | Model | Rotation-peak baseline |
|---|---|---|
| Blade rub (S55) | 20/20 | 0/20 |
| Blocked intake (S50) | 15/15 | 0/15 |
| Normal, another day (S55) | 5/20 flagged | 0/20 |
| Normal, after restarts (S52, S54) | 0/56 flagged | 27/56 flagged |

The five false alarms on the other day are three windows with a burst of 5–55 Hz vibration and two unexplained windows (S56, P27). The cause of the bursts is not known, but possibly related to laptop on the fan's table. With everything off the table, 20 windows showed no bursts (S57), so everything was kept off it afterwards. The rotation peak changes by up to 4× from one switch-on to the next on its own (P26), which is why the baseline both misses the faults and false-alarms after restarts.

**Cost on the board**, per 5 s window on one A53 core (S61–S68):

| | |
|---|---|
| Features (Welch PSD, 16 band medians) | 6.4 ms |
| Model (int8, ONNX Runtime, one thread) | 1.4 ms (7.6 ms for the first run) |
| Whole program, CPU | about 1.7–2% of one core, mostly reading the FIFO |
| Memory | 28 MB maximum resident |
| Model file | 25 KB (`model/ae_int8.onnx`) |

**Hardware FIFO in the driver** (S33, S39; 60 s at 1600 Hz, 96,000 samples per run):

| | One interrupt per sample (mainline driver) | Hardware FIFO (this patch) |
|---|---|---|
| Lost samples, SD card read flat out | 17–36 in 2 of 5 runs | 0 in 5 of 5 runs |
| Lost samples, idle | 0 | 0 |
| Interrupts per minute | about 97,000 | about 1,350 |
| Interrupt thread CPU | 25–26% of a core | 9% |

Without the FIFO each sample waits for its interrupt to be handled, and under SD-card load that delay reached over 1 ms (sample intervals 196–1,083 µs against the sensor's 618 µs period), enough to lose samples. With the FIFO the sensor samples on its own clock and the driver reads 64 frames per interrupt in one SPI burst.

**Reference threshold.** A threshold on the median vibration noise between 300 and 420 Hz (`tools/detect.py`, S51) separates normal from blocked in 30/30 windows of the session it was tuned on, but its band and cutoff were chosen after looking at blocked recordings, so it is a reference, not a rival. It calls a cold switch-on blocked for up to 80–110 s, and it was not tested on the rub or on another day.

### Limits

- One fan on one mount. Recordings are from two days; the live tests on the board are from the second of them (S62–S66) and a third day (S68). A lighter or heavier block and a lighter rub were not tested.
- The blocked intake is caught with little margin: its lowest window scores 1.06× the threshold live on the first day, 2.25× on the second (1.3× on the PC test set). The card is taped on by hand each time, so a lighter block may be missed.
- A spin-up looks like a fault to the model, so the program holds its verdict for 3 min after a switch-on or after it starts (P25). In the live runs the spin-up scores fell below the threshold within 80 s, also after the fan had been off overnight (S68).
- Settled normal running gives an occasional flagged window, one or two at a time (P33): over the live runs, 8 of 1,007. The first pair came while a laptop was on the fan's table, which may have caused it, but the next run, with the laptop off the table, also had a flagged pair (S62). One pair was a 5–55 Hz burst like the table bursts; two single windows were 1–3 dB rises above 256 Hz; the cause of these is unknown. The 3-in-a-row alarm rule hides these, and the per-window verdicts are still printed.
- Lab setup: the sensor is on jumper wires (SPI at 1 MHz), and root has an empty password on the serial console (no network login is installed).

## How it works

**Hardware.** BeaglePlay; BMI160 breakout wired to the mikroBUS header (J21) over SPI, INT1 to the header's INT pin (`GPIO1_9`) (S18, S19); Adafruit 6 cm 5 V USB fan with 11 blades on its own USB charger, the breakout in a mini breadboard stuck to the fan's housing with its adhesive foam backing (S41–S47). The fan runs at about 50 Hz (rotation), so blade-pass is about 550 Hz, below the 809 Hz Nyquist frequency of the sensor's real 1617.8 Hz rate.

![The whole setup: BeaglePlay wired to the BMI160 in a mini breadboard on the fan, which stands on the table in a clamp that weighs it down](docs/images/setup.jpg)

![BMI160 breakout wired to the mikroBUS header](docs/images/bmi160-wiring.jpg)

![Fan with the sensor on its frame and the intake partly blocked](docs/images/fan-mount-blocked.jpg)

**Image** (`kas.yml`, `meta-vibmon/`): Yocto scarthgap with poky and TI's `beagleplay-ti` machine from meta-ti, on TI's 6.12 kernel.

- `recipes-kernel/linux`: a device-tree overlay for the BMI160 on mikroBUS SPI (`k3-am625-beagleplay-bmi160.dtbo`), the FIFO patch to `drivers/iio/imu/bmi160`, and a config fragment.
- `recipes-bsp/vibmon-uenv`: a `uEnv.txt` that makes U-Boot apply the overlay.
- `recipes-framework/onnxruntime`: ONNX Runtime 1.20.1 from TI's meta-arago-extras, copied without its unit tests and Python bindings (P32).
- `recipes-apps/vibmon`: the board program, the model, its settings and three test recordings.

**Driver FIFO patch.** The mainline driver reads each sample with its own SPI transfers on a data-ready interrupt. The patch adds FIFO mode: the chip buffers accel frames and raises a watermark interrupt, the driver reads them in one burst and timestamps them from the time the FIFO length is read (S34–S39, P23). It is enabled by leaving the IIO trigger empty and setting `buffer/watermark`.

**Model** (`tools/train.py`, S58). The model is an autoencoder: a small neural network trained to copy its input to its output through a narrow middle layer. Squeezed through that layer, it can only learn what normal vibration looks like. A window that differs from normal comes out copied badly, and the size of that error is the fault score. Only normal data is needed to train it, so it can catch faults it has never seen.

1. *Features: 16 numbers per 5 s window.* The window's power spectral density (PSD; how much vibration there is at each frequency) is computed with Welch's method (1024-point Hann segments, 50% overlap) on each axis, and the three axes are added. The range 5–809 Hz is split into 16 equal bands of about 50 Hz, and each band is reduced to the median of its PSD bins, then to log10 (a decibel-like scale, so a 2× change is the same step at any level). The median, not the mean, is used because the fan's own lines (rotation at about 50 Hz, its harmonics, blade-pass at about 550 Hz) are narrow peaks that move with speed and change strength from one switch-on to the next (P26). The median of a band ignores them and follows its broad noise, which is what a rub (more noise everywhere, most above 400 Hz) and a blocked intake (less airflow noise around 300–400 Hz) change.
2. *The network.* The 16 numbers are centered on their training mean and scaled so that 1 unit is 1 dB. Then: 16 → 16 → 4 → 16 → 16, dense layers with tanh, written and trained in numpy (no ML framework). The 4-number middle layer is the squeeze. Score = mean squared difference between the 16 inputs and the 16 outputs.
3. *Five models averaged.* Five networks are trained from different random starting weights, and their scores are averaged. With one network, the threshold moved from 0.50 to 0.89 depending on the starting weights (P30).
4. *Training data.* Eight 30 s recordings of settled normal running from two days (40 windows). No fault, spin-up or restart recordings are used for training or for choosing the threshold.
5. *Threshold.* A model scores its own training windows unrealistically low, so the threshold comes from data it has not seen: each training recording is scored by a model trained on the other seven, and the highest of those scores × 3 is the threshold (0.467). A window scoring above it is a FAULT. The × 3 is a safety margin for normal variation that eight recordings don't cover, mostly restarts and other days. Without it (× 1), 15–31 of 41 normal windows after a restart were flagged; × 2 still flagged up to 9; × 3 flagged at most 1 and still caught every blocked window (S53). It was chosen on those normal restart windows, not on the faults. The cost is a thin margin on the blocked intake: its weakest live window scored 1.06× the threshold on one day and 2.25× on another, so a lighter block might be missed.
6. *Export for the board.* The trained models are written as one ONNX graph that takes the 16 log10 band values and returns the score, with the centering, scaling and error inside it, so the board only computes the PSD, the band medians and log10. It is then quantized to int8 (static, QDQ): only the matrix multiplies run in int8, and the error is computed against an unquantized copy of the input. Quantizing more made the int8 model clip every input to its normal range, so faults scored as normal (P29). The int8 verdicts match the float model's on all 218 test windows.

**Board program** (`src/vibmon.c`, S61, S64). Sets up the FIFO as `tools/record.sh` does, reads 8,089 samples (5 s), computes the same features in C (within 7e-7 of the Python code), runs the model through the ONNX Runtime C API and prints one line per window:

```
     t  verdict   score  alarm  rot Hz  rot peak  baseline  feat ms  model ms
   235  normal      0.114  -        50.6  5.81e-03  normal       6.40     1.405
```

"fan off" when there is no rotation line (the strongest bin in 40–60 Hz under 30× that band's median), "waiting" for 3 min after a switch-on, then normal or FAULT, with ALARM after 3 FAULT windows in a row and the rotation-peak baseline alongside.

## Build and run

Build the image with [kas](https://kas.readthedocs.io/) (layers pinned in `kas.yml`). The build was done in the kas 4.8 container, the last on Debian 12, which scarthgap supports:

```bash
docker run --rm --user root -v "$PWD":/work -w /work -e USER_ID=$(id -u) -e GROUP_ID=$(id -g) -e BB_NUMBER_THREADS=4 -e PARALLEL_MAKE="-j 4" ghcr.io/siemens/kas/kas:4.8 build kas.yml
```

ONNX Runtime is heavy to build: 8 tasks × 8 jobs ran a 14 GB machine out of memory, 4 × 4 worked (P31). TI's kernel git server may refuse clones; fetching the pinned commit from TI's GitHub mirror into the download directory works around it.

Flash the SD card and boot the BeaglePlay from it with USR held at power-on:

```bash
sudo bmaptool copy build/deploy-ti/images/beagleplay-ti/vibmon-image-beagleplay-ti.rootfs.wic.xz /dev/sdX
```

On the board, as root on the serial console:

```bash
vibmon
```

Options: `-v` adds the 16 model inputs to each line; `-w 0` skips the hold when the fan is known to be settled; `-a N` sets the windows in a row for an alarm; `-n N` stops after N windows; `-f file.bin` reads a recording instead of the sensor, for example `vibmon -f /usr/share/vibmon/test/s2-rub-1.bin`.

Training on a PC needs Python with numpy, onnx and onnxruntime (no PyTorch):

```bash
python tools/train.py
```

It reads the recordings in `data/rec/` and writes `model/ae.onnx`, `model/ae_int8.onnx` and `model/ae.json`.

## Repository

| Path | Contents |
|---|---|
| `kas.yml`, `meta-vibmon/` | Yocto build and the project's layer |
| `src/vibmon.c` | Board program |
| `model/` | Trained model, float and int8, and its settings |
| `tools/` | Recording (`record.sh`), serial transfer, the FIFO measurements (`baseline.sh`), spectra, the reference detector (`detect.py`), model training (`train.py`) and the earlier model check (`ae_check.py`) |
| `data/rec/` | Raw recordings: s16le x, y, z at 1617.8 Hz, with a `.txt` for each |
| `data/live/` | Output of the live runs on the board |
| `LOG.md` | Steps and problems, in order |
| `LOG-SUMMARY.md` | The log summarized: stages, the problems that mattered, where it ended |
