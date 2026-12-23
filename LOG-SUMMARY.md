# Project log, summarized

A short, high-level version of [LOG.md](LOG.md): what was done in what order, the problems that mattered, and where it ended. The step (S) and problem (P) numbers point into the full log for the details and measurements.

The project took four days, 2026-12-20 to 2026-12-23, in eight stages.

## 1. A minimal Linux image that boots (S1–S12)

Wrote `kas.yml` pinning Yocto scarthgap, poky and TI's meta-ti, and built `core-image-minimal` for the BeaglePlay on TI's 6.12 kernel. Flashed it to an SD card and booted it: the whole chain (TI's boot loaders, U-Boot, GRUB, kernel) came up to a login prompt on the serial console.

Problems that mattered:

- Root could not log in (P5): since scarthgap, a password-less root needs an explicit image feature. Added it; acceptable only because the board is reached over serial with no network login.
- The image held no kernel modules at all (P10), so neither the SPI controller nor the RTC drivers existed on the board.

## 2. Getting the sensor to talk (S13–S31)

Added the project's own layer, `meta-vibmon`: a config fragment that builds the mainline BMI160 driver, and an image with only the modules it needs. Worked out the mikroBUS pin mapping from the schematic (the docs have no pin table, P14), wired the BMI160 breakout over SPI (its pins carry I²C names, P15; its INT1 pad had no pin, P16), and wrote a device-tree overlay that U-Boot applies through a `uEnv.txt`.

Problems that mattered:

- The board kept booting its factory U-Boot from the eMMC, which ignores the overlay (P18). The fix is holding the right button at power-on.
- Single readings were right, but streamed samples were wrong after the first channel (P19). The sensor was missing the very short chip-select gap between back-to-back SPI reads and running them together. Tested gaps without rebuilding by editing the device tree from U-Boot: 2 µs or more fixed it. The overlay now asks for 10 µs.

Result: the sensor streams correct samples at 1600 Hz through the IIO buffer (S31).

## 3. Measuring the driver, then adding the hardware FIFO (S32–S39)

Measured the mainline driver as it is: one interrupt per sample costs a quarter of one CPU core, and under heavy SD-card reads it lost samples in 2 of 5 runs (P22). Wrote FIFO support for the driver as a kernel patch: the chip buffers samples and the driver reads 64 at a time in one SPI burst on a watermark interrupt.

Problem that mattered: the first version's timestamps sometimes jumped by one batch (P23), because a second path into the driver could read the FIFO between the interrupt and its handler. Fixed by timing each batch from when the FIFO length is read.

Result (S39): no lost samples under the same SD load in 5 of 5 runs, 70× fewer interrupts, and 9% of a core instead of 25%.

## 4. The fan, and finding what to measure (S40–S51)

Stuck the sensor's breadboard to a small USB fan (11 blades) and recorded it. The fan turns at about 50 Hz, so blade-pass is about 550 Hz, inside what 1600 Hz sampling can see (orders above that fold back, P24).

The first mount failed: the fan sat in a clamp that shifted whenever the intake was covered, and that shift changed the vibration far more than the fault did (S46). Reworked it so the clamp never moves and the block (part of an index card) goes on and off without touching the fan (S47). With that, a blocked intake showed clearly as less airflow noise around 300–420 Hz (S50). A hand-tuned threshold on that band became the reference detector (S51).

## 5. Surprises in "normal" running (S48–S57)

Three things about the fan itself shaped everything after:

- A switch-on looks like a fault (P25). From cold, the fan takes up to 2–3 minutes to reach speed, and during that time it moves less air, just like a blocked intake. Decided the board program would hold its verdict for 3 minutes after a switch-on.
- The vibration peak at the rotation frequency, the obvious feature and the planned baseline, changes up to 4× from one switch-on to the next with nothing touched (P26). So a threshold on it both misses faults and false-alarms after restarts. It also made the planned second fault, an added imbalance, hard to see, since that shows in the same peak; a blade rub (a strip of zip tie slid into the blades' path) was recorded instead (S55).
- Short bursts of low-frequency vibration came through the table (P27), likely from the laptop on it. With everything off the table, the bursts stopped (S57), so it was kept clear from then on.

## 6. The model (S53, S56, S58)

An autoencoder trained only on normal running: 16 band levels per 5 s window, squeezed through a 4-number layer, scored by how badly it copies a window back. Bands use the median, so the fan's moving, changing peaks (P26) are ignored. Tested first on the PC (S53, S56), then trained for the board (S58) and exported to ONNX, float and int8. The threshold is 3× the highest score on held-out normal recordings, a margin chosen on normal restart windows, not on the faults.

Problems that mattered:

- The first int8 model flagged nothing, faults included (P29): quantizing clipped every input to its normal range before the error was taken. Fixed by quantizing only the matrix multiplies and comparing against an unquantized copy of the input.
- With a single network the threshold moved from 0.50 to 0.89 depending on the random starting weights (P30). Averaging five networks steadied it.

Result on unseen recordings (S58): every blocked and rub window caught; the rotation-peak baseline caught none of either and flagged half the restart windows.

## 7. Running it on the board (S59–S66)

Added ONNX Runtime to the image from TI's layer. Its build first ran the PC out of memory and froze it (P31), then filled the disk with unit tests nobody asked for (P32); fixed with fewer parallel jobs, a memory cap, and a trimmed copy of the recipe. Wrote the board program in C (`src/vibmon.c`): it reads the FIFO, computes the same features as the Python training code, runs the model and prints a verdict every 5 s next to the baseline's.

Live on the board, both faults were flagged in every window and raised an alarm at 15 s; normal running over 60 minutes flagged 3 of 720 windows (S65, S66). Settled normal running gets an occasional flagged window or pair, cause unknown (P33), so the program only raises an alarm after 3 flagged windows in a row (S64), which normal running never reached.

## 8. Another day (S67–S68)

Rewrote the README with the results (S67). Then repeated the live tests the next day, after the fan had been off overnight (S68): the cold start settled within the hold, both faults were flagged in every window again, and normal running flagged 1 of 104 windows with no alarms.

## Where it ended

The goal was met: an int8 model trained only on normal data runs on the board under a custom Yocto image, reads the sensor through a driver extended with FIFO support, catches both faults live on two days, and beats the rotation-peak baseline, which caught neither. Results and limits are in the [README](README.md#results).

Still open, all minor or optional: the cause of the occasional normal window flagged (P33), a thin margin on the blocked intake (a lighter block was not tested), a faster SPI clock to cut CPU further, and two cosmetic kernel items (P17, P21).
