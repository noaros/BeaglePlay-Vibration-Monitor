# Project log

A record of the steps taken on this project, newest at the bottom, with problems called out in detail (symptom, cause, fix, status). Host-specific details (paths, user names, network details) are left out on purpose.

Steps are numbered S1, S2, … and problems P1, P2, …, both continuing across dates. A step that ran into a problem names it (**→ P5**); a step that fixes one says so (**fixes P5**). Each problem gives the step where it was found and the step(s) that fixed it.

## 2026-12-20

### Steps

- **S1.** Started from an empty repo (README with the goal only). No files from the earlier attempt are reused; only the build host's shared Yocto download and sstate caches are, since BitBake re-checks everything in them by checksum.
- **S2.** Checked free disk space on the build host: too little for a build (**→ P2**). Removed the earlier attempt's working tree (**fixes P2**).
- **S3.** Looked up the current scarthgap commit of each layer (**→ P1**) and wrote `kas.yml` with `https://` URLs (**fixes P1**): Yocto scarthgap (5.0 LTS), machine `beagleplay-ti` (TI's `linux-ti-staging` 6.12 kernel), image `core-image-minimal`. Only the layers needed to boot: poky (`meta`, `meta-poky`), meta-arm (`meta-arm`, `meta-arm-toolchain`, required by meta-ti-bsp) and meta-ti (`meta-ti-bsp`). Pinned to poky `682da15a`, meta-arm `0a4b911d`, meta-ti `1b07747a`.
- **S4.** Enabled `rm_work` to keep the build folder small (**P2**), and added a `.gitignore` for the build folder and layer checkouts.
- **S5.** Built in the kas 4.8 container (Debian 12 based; the host's own distro is not a tested scarthgap host), with 8 BitBake threads and `-j 8` (host has 14 GB RAM and no swap). 6817 tasks, all succeeded, no warnings or errors; 6329 came from the sstate cache, so it took 7.5 minutes. Build folder: 9.8 GB.
- **S6.** Located the output (**→ P3**): `core-image-minimal-beagleplay-ti.rootfs.wic.xz` and its `.wic.bmap`, in `build/deploy-ti/images/beagleplay-ti/`.
- **S7.** Flashed the image to a 32 GB microSD card with `bmaptool copy` (91 MiB written, 3.5 s) (**→ P4**). The card now has a 128 MiB FAT boot partition (`tiboot3.bin`, `tispl.bin`, `u-boot.img`, kernel `Image`) and a 117 MiB ext4 root partition.
- **S8.** Booted the board from the card (USR button held at power-on) with the serial console captured. Boot chain worked end to end: R5 SPL, A53 SPL, U-Boot 2025.01, GRUB 2.12 (via U-Boot's EFI boot), then TI's kernel 6.12.57 (`Machine model: BeagleBoard.org BeaglePlay`, AM62X SR1.0 GP, 2 GiB DRAM). Root file system mounted from the card at about 2.6 s, SysV init reached runlevel 5 and the login prompt appeared on the serial console. Boot messages: **→ P6, P7, P8**. Stopping the capture: **→ P9**. Logging in: **→ P5**.
- **S9.** Added `empty-root-password` and `allow-root-login` to `EXTRA_IMAGE_FEATURES` in `kas.yml` and rebuilt: 6817 tasks, 15 rerun, no warnings or errors (**fixes P5**, in the build).
- **S10.** Reflashed the card with the rebuilt image (3.5 s with `bmaptool`). Checked on the card before booting: root's password field in `/etc/passwd` is now empty (the image has no `/etc/shadow`), where before the account was locked (**P5**).
- **S11.** Booted the reflashed card and logged in as root on the serial console (**fixes P5**, confirmed). Stopped the capture with a pattern that matches only the Python process (**P9** fix applied; the shell survived).
- **S12.** Looked around the running system: kernel `6.12.57-ti-g14023e509923`, 4 cores, 1.9 GiB RAM, about 59 MB used at idle. Checked the clock (**→ P6**, cause found), network config (**→ P7**, cause found), kernel modules (**→ P10**), the sensor driver and SPI (**→ P11**) and root file system size (**→ P12**).
- **S13.** Read the board device tree in TI's kernel source: the mikroBUS SPI controller (`main_spi2`) is already enabled (`status = "okay"`) with its pins, so it only lacks its driver module (**P10**). This corrects an earlier note (from before this restart) that it wasn't enabled. The board also has a TI BQ32000 RTC on I2C at 0x68 (driver `CONFIG_RTC_DRV_BQ32K=m`), besides the SoC's own RTC (**P6**).
- **S14.** Added this repo's own layer, `meta-vibmon`, to `kas.yml`, with:
  - a `linux-ti-staging_6.12.bbappend` that adds a config fragment `bmi160.cfg` (`CONFIG_BMI160=m`, `CONFIG_BMI160_SPI=m`) through TI's `KERNEL_CONFIG_FRAGMENTS` (for **P11**);
  - an image recipe `vibmon-image` (`core-image-minimal` plus only the kernel modules needed: BMI160 SPI, the McSPI controller, both RTCs) (for **P10**), now the build target.
- **S15.** Built `vibmon-image`: 6817 tasks, 54 rerun (the kernel and image), no warnings or errors. Checked the result: the kernel `.config` has `CONFIG_BMI160=m` and `CONFIG_BMI160_SPI=m` (**P11**, driver part); the image manifest lists `bmi160-spi`, `spi-omap2-mcspi`, `rtc-bq32k` and `rtc-ti-k3`, plus their dependencies pulled in automatically (`bmi160-core`, `industrialio-triggered-buffer`, `kfifo-buf`) (**P10**). Output: `vibmon-image-beagleplay-ti.rootfs.wic.xz`. No sensor is wired yet, so the board test can only show the modules load and the SPI controller appears.
- **S16.** Flashed `vibmon-image` to the card (3.6 s). Checked on the card: the seven module files are in `/lib/modules/` (**P10**); root file system still 108 MB with 39 MB free (**P12**).
- **S17.** Booted `vibmon-image` (no sensor connected). Modules loaded automatically from the device tree: `spi_omap2_mcspi`, `rtc_bq32k`, `rtc_ti_k3`. The mikroBUS SPI controller is registered as `spi0` (`20120000.spi`, McSPI2) with no devices on it; the BMI160 modules stay unloaded, as expected with nothing in the device tree describing the sensor (**P10** resolved; **P11** waits on the overlay). Both RTCs registered (`rtc0` the BQ32000, `rtc1` the SoC's) (**→ P13**, replaces **P6**).
- **S18.** Worked out the mikroBUS header (J21) pin mapping for the wiring and the overlay (**→ P14**). From the BeaglePlay schematic page for J21 (rendered from the SVG on docs.beagleboard.org): CS = `SPI2_CS0`, SCK = `SPI2_CLK`, MISO = `SPI2_D0`, MOSI = `SPI2_D1`, INT = `GPIO1_9`, RST = `GPIO1_12`, AN = `GPIO1_10`, PWM = `GPIO1_11`. The header's +3.3V pin is fed from `VDD_3V3` through a Schottky diode (D21), so it sits a little below 3.3 V; fine for the BMI160 (1.71 to 3.6 V). Each signal has an ESD diode to ground. D0 as input and D1 as output is the McSPI default, so the overlay needs no pin-direction override. This matches the pin groups in the kernel device tree (S13): SPI2 pins in `mikrobus_spi_pins_default`, `GPIO1_9` muxed as GPIO in `mikrobus_gpio_pins_default`.
- **S19.** Wired the BMI160 breakout to the mikroBUS header (J21) over SPI, with the board powered off. The breakout labels its signal pins by their I²C names (**→ P15**) and had no pin fitted on INT1 (**→ P16**). Wiring, breakout → J21 silkscreen label (wire color); the board labels the SPI data pins COPI and CIPO, the current names for MOSI and MISO:
  - INT1 → INT (purple), the only wire to the header's right-hand column;
  - CS → CS (yellow);
  - SCL → SCK (green);
  - SA0 → CIPO (blue), i.e. MISO, `SPI2_D0`;
  - SDA → COPI (white), i.e. MOSI, `SPI2_D1`;
  - 3V3 → +3.3V (red);
  - GND → GND (black).
  - Not connected: breakout VIN (input to its own regulator for 5 V systems; the board already supplies 3.3 V, and feeding 3.3 V through the regulator would leave the chip less), INT2, and the header's +5V, SCL, SDA, AN, RST, PWM, RX and TX.
  - SPI rather than I²C: faster transfers (up to 10 MHz on SPI against 400 kHz on I²C), so shorter reads and less timing jitter at 1600 Hz and a quick burst read of the 1 KB FIFO later; the SPI driver, controller module and pins were already in place (S13 to S17). The BMI160 starts in I²C mode and switches to SPI on a rising edge of CS; the Linux driver does this with a dummy read at probe.
  - Photo of the finished wiring: [`docs/images/bmi160-wiring.jpg`](docs/images/bmi160-wiring.jpg). The breakout sits on a mini breadboard beside the board, with the serial console cable still attached. The photo also shows the board's RTC battery holder (CR1220) is empty (**P13**).

  ![BMI160 breakout wired to the BeaglePlay mikroBUS header](docs/images/bmi160-wiring.jpg)

- **S20.** Wrote the device-tree overlay `k3-am625-beagleplay-bmi160.dtso`: a `bosch,bmi160` node at chip select 0 on `main_spi2`, `spi-max-frequency` 1 MHz (conservative for jumper wires; the chip allows 10 MHz), interrupt `GPIO1_9` rising edge named `INT1`. The board DTB already enables `main_spi2` with its pins and muxes `GPIO1_9` as a GPIO (S13), so the overlay only adds the sensor. It goes into TI's kernel as a patch in the `linux-ti-staging` bbappend (adds the `.dtso` and its line in `arch/arm64/boot/dts/ti/Makefile`). Checked on the host before building: it compiles with `dtc -@`, and `fdtoverlay` applies it to the built `k3-am625-beagleplay.dtb` (which has `__symbols__`), with the node under `spi@20120000` and its interrupt parent `gpio@601000`.
- **S21.** Worked out how the device tree reaches the kernel. The boot partition holds no DTB and GRUB's `grub.cfg` loads none, so with the EFI/GRUB boot the kernel used the tree U-Boot passed through EFI (`EFI stub: Using DTB from configuration table`). TI's U-Boot environment already has a non-EFI path, `bootcmd_ti_mmc`: it loads `/boot/Image` and `/boot/dtb/${fdtfile}` from the root file system and applies every overlay listed in `name_overlays`; U-Boot's `envboot` runs `uenvcmd` from `uEnv.txt` on the boot partition before its standard boot scan (the `Failed to load 'uEnv.txt'` of **P8**). Added to `meta-vibmon`:
  - recipe `vibmon-uenv`, which deploys a three-line `uEnv.txt` (`fdtfile=ti/k3-am625-beagleplay.dtb`, `name_overlays=ti/k3-am625-beagleplay-bmi160.dtbo`, `uenvcmd=run bootcmd_ti_mmc`); if any step fails, U-Boot falls back to the EFI/GRUB boot without the overlay;
  - `IMAGE_EFI_BOOT_FILES:append = " uEnv.txt"` in `vibmon-image`, so wic puts it on the boot partition;
  - a `KERNEL_DEVICETREE` list in the kernel bbappend (**→ P20**).
- **S22.** Built: 6833 tasks, 66 rerun, no warnings or errors. Flashed (3.5 s) and checked the card: `uEnv.txt` on the boot partition, `k3-am625-beagleplay-bmi160.dtbo` in `/boot/dtb/ti/`, but so are all of TI's other DTBs (**→ P20**); the kernel version gained `-dirty` (**→ P21**).
- **S23.** First boots ran the eMMC's factory U-Boot, not the card's (**→ P18**); the overlay was not applied. Booted again holding the right button.
- **S24.** Booted with the card's U-Boot 2025.01: it loaded `uEnv.txt`, ran `uenvcmd`, loaded the kernel (22 MB), the DTB and the overlay (544 bytes), applied it and started the kernel with `root=PARTUUID=…` from TI's `args_mmc`. The kernel created `spi0.0` with modalias `bmi160`; `bmi160_spi` bound and registered `iio:device0` (name `bmi160`) and trigger `bmi160-dev0`, with the interrupt on `GPIO 9 Edge` (**P11** resolved). The probe logs `Chip id not found: ff` (**→ P17**), but register 0x00 reads `d1` afterwards (through regmap debugfs). Single reads through sysfs are right: at rest, X ≈ 40, Y ≈ 1000, Z ≈ 16,550 raw at 0.000598 m/s² per LSB (±2 g), so Z ≈ 9.9 m/s² (gravity, breakout lying flat), gyro ≈ 0; the same at 100 Hz and 1600 Hz output rate.
- **S25.** Streamed accel X, Y, Z plus timestamp through the IIO buffer with the `bmi160-dev0` (INT1 data-ready) trigger at 1600 Hz: 3,200 samples in 1.99 s (about 1,608 Hz) and 3,223 interrupts counted on `GPIO 9`, so INT1 and the interrupt path work. But the streamed values are wrong (**→ P19**).
- **S26.** Rebuilt with `KERNEL_DEVICETREE_PREFIX` cleared in the kernel bbappend (fixes **P20**): 6833 tasks, 40 rerun, no warnings or errors. The new root file system's `/boot/dtb/ti/` holds only `k3-am625-beagleplay.dtb` and `k3-am625-beagleplay-bmi160.dtbo`. Not yet flashed.
- **S27.** Started debugging **P19**. Put a test script on the board ([`tools/stream.sh`](tools/stream.sh), copied over the serial console): it enables accel X, Y, Z and the timestamp, selects the `bmi160-dev0` trigger, streams N samples at a given rate with `dd`, and counts how many look like the sensor at rest (|X| < 1500, Y between −500 and 2500, Z between 15,000 and 18,000 raw). Reproduced the fault: 0 of 3,200 samples right at 1600 Hz.
- **S28.** Read the chip-select handling in the McSPI driver (`spi-omap2-mcspi.c`). Each register read is one SPI message of two transfers (1 address byte, 2 data bytes), so the driver uses its single-channel mode: chip select is held by the `FORCE` bit from the start to the end of each message, then released, and asserted again for the next message, with only driver overhead in between. This fit the evidence (**P19**): one read per sample (Y alone, 625 µs apart) came back right, but in three reads back to back the 2nd and 3rd came back from registers 2 and 4 bytes further on, the bytes already read in that sample. That is what happens if the BMI160 misses the chip-select-high pulse between reads and carries on its burst. Checked that the SPI core's `spi-cs-inactive-delay-ns` property would take effect here: the core applies it after every chip-select release when the controller has no `set_cs_timing` hook, and McSPI has none.
- **S29.** Tested the chip-select gap without rebuilding: from the board itself, edited `uEnv.txt` on the boot partition so U-Boot runs `fdt set /bus@f0000/spi@20120000/imu@0 spi-cs-inactive-delay-ns <N>` after applying the overlay, then rebooted (a software reboot keeps booting from the card; no button needed) and checked the property under `/proc/device-tree` before streaming. Results, 3,200 samples at 1600 Hz each:
  - no added delay: 0 right;
  - 1 µs: 16 right;
  - 2 µs: 3,200 right;
  - 5 µs: 3,200 right;
  - 10 µs: 3,200 right (Z ≈ 16,500, Y ≈ 1,000, matching the single reads).

  The chip-ID warning at probe (**P17**) stayed with every delay, so it has a different cause.
- **S30.** Made the fix permanent: the overlay sets `spi-cs-inactive-delay-ns = <10000>` (10 µs, five times the measured minimum), with a comment giving the reason and the measurement; the kernel patch is regenerated. Cost: about 30 µs per sample at three reads per sample, of the 625 µs between samples at 1600 Hz. Rebuilding with it.
- **S31.** Built the S30 image: 6833 tasks, 49 rerun, no warnings or errors; the built overlay has `spi-cs-inactive-delay-ns` = 10000. Flashed (3.5 s) and checked the card: the plain three-line `uEnv.txt` again (replacing the S29 test edits), and only `k3-am625-beagleplay.dtb` and `k3-am625-beagleplay-bmi160.dtbo` in `/boot/dtb/ti/` (**P20** confirmed). Booted with the card's U-Boot: the property is in `/proc/device-tree` from the overlay itself, and `tools/stream.sh` gives 3,200 of 3,200 samples right at 1600 Hz and 200 of 200 at 100 Hz (**P19** confirmed fixed).
- **S32.** Wrote the baseline measurement, [`tools/baseline.sh`](tools/baseline.sh) (copied to the board over serial). It streams accel X, Y, Z through the IIO buffer at 1600 Hz with the BMI160 data-ready trigger (one interrupt per sample), timestamps on the monotonic clock (taken in the trigger's interrupt handler) and a 4096-sample kernel buffer, so a slow reader can't lose samples. It reports the period and spread of the sample intervals, the extremes, intervals more than 50/100/250 µs off the period, lost samples (counted from long gaps, and from the time span against the samples received), interrupts against samples, the CPU time of the interrupt thread, and the whole system's busy share. Optional load: N busy-loop processes. Checked the interrupt thread during a capture: `irq/490-bmi160_consumer0`, `SCHED_FIFO` priority 50, and it runs the SPI transfers itself (the `spi0` worker thread is not involved).
- **S33.** Baseline with one interrupt per sample, 60 s (96,000 samples) per run:

  | Run | Runs | Lost samples | Interval range | Spread (SD) | Off by > 100 µs | Interrupt thread CPU |
  |---|---|---|---|---|---|---|
  | Idle | 3 | 0 | 584–658 µs | 0.4–0.6 µs | 0 | 25.1–25.2% of a core |
  | 4 busy loops (all cores busy) | 1 | 0 | 561–670 µs | 0.5 µs | 0 | 25.8% |
  | SD card read flat out (`dd` from the card) | 5 | 0 in 3 runs; about 17–27 and 36 in the other 2 (**→ P22**) | 196–1,083 µs in the bad runs, 551–679 µs in the others | 3.7–13.8 µs | up to 339 | 25.7–25.9% |

  - The sensor's own output rate is 1617.8 Hz (period 618.1 µs), about 1.1% above the nominal 1600 Hz; the BMI160 runs on its own internal oscillator. Matters later for the frequency axis of the vibration features.
  - Busy loops change nothing: the interrupt thread is real-time, so ordinary processes can't delay it.
  - Cost: about 155–160 µs of interrupt-thread time per sample (three separate 3-byte SPI reads at 1 MHz, each with the 10 µs chip-select gap of **P19**, plus driver overhead), so sampling alone takes a quarter of one core. The FIFO should cut both the interrupt rate and the per-sample SPI overhead.

- **S34.** Studied the mainline `bmi160` driver in this kernel (6.12): it has no FIFO support ("TODO: magnetometer, hardware FIFO" in its header) and reads each enabled channel with its own SPI transfer per data-ready interrupt. As a model, read how `bmc150-accel` (another Bosch IIO driver) does it: buffer setup hooks that start the FIFO only when the buffer runs without a trigger, IIO's `hwfifo_set_watermark` and `hwfifo_flush_to_buffer` hooks, and timestamps spread over the frames read in one burst.
- **S35.** Wrote FIFO support as a second kernel patch, [`0002-iio-imu-bmi160-add-hardware-FIFO-support.patch`](meta-vibmon/recipes-kernel/linux/files/0002-iio-imu-bmi160-add-hardware-FIFO-support.patch), added to the bbappend:
  - With the data-ready trigger selected, the driver works as before (one interrupt per sample), so the baseline stays reproducible.
  - With no trigger, the buffer runs in IIO's software mode and the driver uses the chip's 1 KB FIFO: header mode (each frame starts with a header byte), accel and/or gyro frames depending on the enabled channels, watermark interrupt routed to INT1. The interrupt thread reads the FIFO length, then the whole FIFO in one SPI burst, and pushes the frames.
  - Overflow: in header mode the chip reports frames it had to drop with a skip frame; the driver keeps their places in the frame count and logs a rate-limited "FIFO overflow" warning, so loss is visible.
  - Timestamps: frames are numbered from the start of the run, and each frame's time sits on a grid. The grid's period is estimated from the first and latest watermark interrupts (it converges on the sensor's own clock, which runs 1.1% fast, S33); its phase follows the interrupt times slowly (1/8 of each error), so one late interrupt barely moves it.
  - Watermark: set through the buffer's standard `watermark` file, in frames (1–145); the chip counts in 4-byte units, so the driver rounds and shows the value in effect in `buffer/hwfifo_watermark`.
  - Built: kernel modules compile without warnings; image built (6833 tasks).
- **S36.** Extended [`tools/baseline.sh`](tools/baseline.sh) with a mode argument: `trigger` (as in S33) or `fifo` with a watermark (default 64 frames, about 40 ms at 1600 Hz; the FIFO holds 146 accel frames, about 90 ms). In FIFO mode it measures the interrupt thread `irq/NNN-bmi160` and counts the driver's overflow warnings; since FIFO timestamps are estimates, their gaps (not their spread) are what count as lost samples.

- **S37.** Flashed the S35 image (3.3 s); the card's U-Boot booted it, and the driver shows the new `buffer/hwfifo_*` files. Copying `baseline.sh` over serial needed a change: its tab indentation set off the board shell's tab completion and garbled the file, and the board has no `base64`, so it now goes over with tabs turned into spaces (checksum matched). Results, at rest unless noted:
  - FIFO, 10 s: 16,000 of 16,000 samples right (Z ≈ 16,400, as in S31), 0 lost, 1617.7 Hz, 226 interrupts instead of 16,000, interrupt thread 8.5% of a core (52 µs per sample) instead of 25%.
  - Trigger mode, 10 s, as a check that it still works as before: 16,000 of 16,000 right, 0 lost, 16,023 interrupts, 24.2% of a core. Same as S33.
  - FIFO under the S33 SD-card read load, 5 runs of 60 s (96,000 samples each): 0 samples lost in any run and no overflow warnings from the driver (the S33 baseline lost samples in 2 of 5 runs, **P22**). About 1,350 interrupts per run, 9.0% of a core (55.6 µs per sample). The rest of the cost is the SPI burst itself: 448 bytes at 1 MHz take about 3.6 ms per interrupt.
  - One of the 5 runs showed a timestamp jump of +39.5 ms, then −38.3 ms on the next batch (**→ P23**). It isn't data loss: the sample count and time span match the other runs exactly.
- **S38.** Fixed **P23**: each flush now notes the time when it reads the FIFO length, when the frame count is exact (the newest frame arrived on average half a period earlier), and the grid follows those observations at 1/16 per batch. The interrupt's own time is no longer used. Rebuilt: no warnings.

- **S39.** Flashed the S38 image (driver on the card checked byte for byte against the build) and repeated the FIFO runs, 60 s (96,000 samples) each, watermark 64 frames. Compared with the S33 baseline:

  | | Trigger, one interrupt per sample (S33) | FIFO (S39) |
  |---|---|---|
  | Lost samples, idle | 0 | 0 (1 run) |
  | Lost samples, SD card read flat out | 17–36 in 2 of 5 runs | 0 in 5 of 5 runs, no overflow warnings |
  | Interrupts per minute | about 97,000 | about 1,350 |
  | Interrupt thread CPU | 25–26% of a core | 8.9–9.0% |
  | System busy, idle run | – | 2.8% |
  | Samples right at rest | 3,200 of 3,200 (S31) | 96,000 of 96,000 |

  - The timestamp jump of **P23** didn't come back: intervals stay within 602–655 µs in every run, SD load included. The steps of up to about 35 µs where one batch meets the next are the grid's phase corrections from the length-read time; within a batch the spacing is the estimated period, 618.13 µs, matching the sensor's measured rate (S33).
  - What's left of the CPU cost is mostly the SPI burst: about 450 bytes at 1 MHz per interrupt. A faster SPI clock (the BMI160 allows 10 MHz) would cut it further, if the jumper wiring allows it.

- **S40.** Started the fan setup (the 6 cm 5 V USB fan as the vibration source). Physical plan: BMI160 breakout fixed rigidly to the fan's frame (thin double-sided tape, hot glue or a zip tie; no foam or putty, which damp the vibration), in a marked spot and orientation kept the same for every recording; jumper wires unchanged and taped down between fan and board so they neither pull on the header nor add their own vibration; fan in a fixed place on a hard surface, powered from a separate USB charger so its motor noise and current stay off the board's supply. The fan has **11 blades**, so the blade-pass frequency is 11× the rotation frequency. At 1600 Hz sampling it must stay below about 640 Hz to be measured cleanly, which holds only up to about 58 rotations per second (3,490 RPM); the fan's real speed comes from the first fan-on recording. If blade-pass is higher, the rotation peak and its low harmonics (where an imbalanced blade shows) are still well within range, and the BMI160's gyro can sample at up to 3200 Hz as a fallback.

- **S41.** Mounted the sensor on the fan; the way the fan is held was changed in S43 (photo: [fan mount](docs/images/fan-mount.jpg); EXIF stripped, the board's serial sticker blurred). Choices made along the way:
  - Mount on the fan's square plastic housing, the part the motor is fixed to. The metal guard (which encloses the housing) is half on, half off, and stays that way for every recording: the half on the side facing the table stays on so the fan, lying flat, rests on it and the blades don't touch the table; the other half is off so the sensor can reach the housing. A thin guard can ring and rattle at its own frequencies, so peaks that match neither the rotation nor blade-pass may come from it. On the open side, the blocked-intake fault will be made with a piece of stiff card taped to the housing's border (loose tape could sag into the blades), and the fan's USB is unplugged whenever it is handled.
  - The BMI160 breakout stays in its mini breadboard (wiring unchanged), and the breadboard is stuck to the face of the housing with its own adhesive foam backing. Foam softens the higher frequencies, so the blade-pass peak may come through weaker than the rotation peak; the first recordings will show whether that matters.
  - The fan runs from its own USB charger, not from the board.
  - Points from the photo, to settle before the first recording: the breadboard covers much of the fan's motor-side face, and the fan lies flat on the table, so airflow on both faces may be partly blocked already in the "normal" state, which would muddy the blocked-intake fault; and the jumper wires still hang loose between fan and board.

- **S42.** Wrote the recording tools (not yet run on the board):
  - [`tools/record.sh`](tools/record.sh) (on the board): records accel X, Y, Z at 1600 Hz in FIFO mode into `~/rec/<label>.bin` (6 bytes per sample, no timestamps: in FIFO mode samples come at the sensor's fixed rate, about 1617.8 Hz, with no gaps unless the driver logs an overflow) and `~/rec/<label>.txt` (scale, watermark, overflow count).
  - [`tools/serial_fetch.py`](tools/serial_fetch.py) (on the PC): copies a recording off the board over the serial console, since there is no network in this location. The board prints it with `od -v -x` between markers; the script rebuilds the bytes and checks the board's md5sum. About 2.5 minutes per minute of recording, which is fine.
  - [`tools/serial_put.py`](tools/serial_put.py) (on the PC): sends a script to the board as a heredoc, with tabs turned into spaces (S37).
  - Decided to record with the mount as in S41 (fan lying flat, breadboard on its face, wires loose) rather than adjust it first. Replaced before any recording by the upright mount of S43.

### Problems

- **P1. poky did not answer over `git://`.** Found in S3; fixed in S3.
  - Symptom: `git ls-remote git://git.yoctoproject.org/poky` hung past 60 s; the same server answered at once over HTTPS.
  - Cause: probably the git protocol port (9418) is blocked or filtered on this network.
  - Fix: every layer URL in `kas.yml` uses `https://`.
  - Status: resolved.
- **P2. Not enough disk space to build.** Found in S2; fixed in S2 and S4.
  - Symptom: 24 GB free on the build disk, less than a build needs (about 14 GB of build output plus caches).
  - Fix: removed the earlier attempt's tree (15 GB freed) and enabled `rm_work`.
  - Status: resolved for now (28 GB free after the build); watch it as layers are added.
- **P3. Images not where expected.** Found in S6.
  - Symptom: no `build/tmp/deploy/images/` folder after a successful build.
  - Cause: meta-ti builds the R5 boot loader as a second multiconfig (`tmp-k3r5`) and puts the shared output in `build/deploy-ti/images/beagleplay-ti/`.
  - Status: not a fault; the flash step uses that path.
- **P4. Host still showed the card's old partitions after flashing.** Found in S7; fixed in S7.
  - Symptom: right after `bmaptool` finished, `lsblk` still listed the card's previous layout (boot, swap, rootfs).
  - Cause: the kernel had not re-read the partition table; the data on the card was already correct.
  - Fix: `blockdev --rereadpt` on the card, then checked with `fdisk -l` and by mounting the boot partition read-only.
  - Status: resolved; harmless, but easy to mistake for a failed flash.
- **P5. Cannot log in: root is locked.** Found in S8; fixed in S9, checked on the card in S10, confirmed on the board in S11.
  - Symptom: at the serial login prompt, `root` gives `Login incorrect` at once, without asking for a password.
  - Cause: since scarthgap, an image only allows a password-less root login when the image feature `empty-root-password` is set (the older `debug-tweaks` bundled it). `kas.yml` set no image features, so the root account was locked.
  - Fix: add `empty-root-password` and `allow-root-login` to `EXTRA_IMAGE_FEATURES` in `kas.yml`. This is acceptable only because the board is a lab device reached over its serial console, and the image has no SSH server or other network login. No password is set or stored in the repo.
  - Status: resolved; confirmed by logging in on the board in S11.
- **P6. `hwclock` errors at boot, clock at 2018.** Found in S8; cause found in S12; resolved in S17.
  - Symptom: three `hwclock: can't open '/dev/misc/rtc'` lines, and the date shows `Fri Mar 9 12:34:56 UTC 2018`.
  - Cause: the AM62x's on-chip RTC driver (`CONFIG_RTC_DRV_TI_K3`) is built as a module, and the image contains no kernel modules (P10), so there is no `/dev/rtc0` and `/sys/class/rtc` is empty. Even with it, the clock would not keep time across power-off without a battery, and there is no network time without Ethernet.
  - Status: resolved in S17 (both RTC drivers load); what remains is P13.
- **P7. No network at boot.** Found in S8.
  - Symptom: `udhcpc` gets no lease on `eth0`, then `ip: SIOCGIFFLAGS: No such device` for a second interface.
  - Cause: no Ethernet cable connected (expected). Poky's default `/etc/network/interfaces` lists many interfaces (`wlan0`, `eth1`, `usb0` and others); under Linux this board has only `eth0` (U-Boot's `eth1` is a second switch port that Linux doesn't expose here), so bringing up `eth1` fails. Found in S12 with `ip link`.
  - Status: open, low priority; the board is reached over serial.
- **P8. Harmless boot messages noted.** Found in S8.
  - U-Boot: `Failed to load 'uEnv.txt'`, `Cannot persist EFI variables without system partition`, a random MAC for the second Ethernet port; GRUB: `serial port 'com0' isn't found` (GRUB's own console only, the kernel console works).
  - Status: none stopped the boot; no action.
- **P9. Tooling slip on the host.** Found in S8; fixed in S8.
  - Symptom: stopping the serial capture with `pkill -f <script name>` also killed the shell that ran it, so the next command in it never ran.
  - Cause: that shell's own command line contained the same name, so `pkill -f` matched it too.
  - Fix: stop background jobs by PID or job ID instead.
  - Status: resolved.
- **P10. The image contains no kernel modules.** Found in S12; fixed in S14; confirmed in S17.
  - Symptom: `/lib/modules/6.12.57-ti-g14023e509923/` exists but holds no `.ko` files; `lsmod` is empty.
  - Cause: `core-image-minimal` installs only the kernel image; modules are separate packages that nothing pulls in. TI's kernel config builds many needed drivers as modules, including the RTC (P6), the SPI controller for mikroBUS (`CONFIG_SPI_OMAP24XX=m`) and the IIO triggered buffer (`CONFIG_IIO_TRIGGERED_BUFFER=m`) the BMI160 driver uses.
  - Fix (planned): install only the modules needed, not all of them (P12), via `IMAGE_INSTALL` of the specific `kernel-module-*` packages.
  - Status: resolved in S17 (fixed in S14, built in S15).
- **P11. BMI160 driver not built.** Found in S12; driver built in S14 and S15; device tree added in S20 and S21; resolved in S24.
  - Symptom: `/proc/config.gz` shows `# CONFIG_BMI160_SPI is not set` and `# CONFIG_BMI160_I2C is not set`. Also no SPI controller is registered (`/sys/class/spi_master/` empty) and no IIO devices.
  - Cause: TI's defconfig doesn't enable this sensor. The empty SPI list is expected: the mikroBUS SPI controller isn't enabled in the board device tree (needs the overlay) and its driver is a module (P10).
  - Fix: a kernel config fragment enabling `CONFIG_BMI160_SPI` in a `linux-ti-staging` bbappend (S14), plus the device-tree overlay applied by U-Boot (S20, S21).
  - Status: resolved in S24 (driver bound, `iio:device0` present, single reads correct).
- **P12. Root file system is sized to fit, with little room.** Found in S12.
  - Symptom: `/` is 107.5 MB with 38 MB free, on a 32 GB card.
  - Cause: the image's ext4 partition is sized from its contents plus a small margin, and nothing grows it on first boot.
  - Status: open; fine for now, but ONNX Runtime, kernel modules and recorded data will not fit. Fix later by setting a larger root file system size, or growing the partition.
- **P13. Board RTC has lost its time.** Found in S17; cause confirmed in S19.
  - Symptom: `bq32k 0-0068: Oscillator Failure. Check RTC battery.` at boot, then `hwclock: RTC_RD_TIME: Invalid argument`; the date stays at 2018.
  - Cause: the BQ32000 has no backup power: the board's CR1220 holder is empty (seen in the S19 photo), so its oscillator stopped and its time is invalid until set. Fitting a CR1220 cell would keep it running.
  - Status: open, low priority. Nothing in this project needs wall-clock time on the board; timing uses the monotonic clock.
- **P14. No pin table in the BeaglePlay docs.** Found in S18; worked around in S18.
  - Symptom: the expansion, design and mikroBUS tutorial pages describe the header but give no mapping from header pins to SoC signals; the expansion page's mikroBUS section has a "TODO".
  - Cause: the mapping only appears in the schematic, which the docs show as an image. Its labels are drawn as shapes, so the SVG can't be searched as text.
  - Fix: rendered the schematic SVG to an image and read the nets off it, then checked them against the pin groups in the kernel device tree.
  - Status: resolved.
- **P15. Breakout pins carry I²C names.** Found in S19; resolved in S19.
  - Symptom: the breakout's signal pins are labeled SCL, SDA, CS and SA0, with no SPI names on it, while the board's header uses SCK, COPI and CIPO (the schematic and most docs say MOSI and MISO).
  - Cause: the BMI160 shares pins between I²C and SPI, and the breakout is labeled for I²C. In SPI mode SCL is the clock, SDA is data into the chip, and SA0 (the I²C address select) is data out of the chip.
  - Fix: wired SCL → SCK, SDA → COPI (MOSI), SA0 → CIPO (MISO). The header's own SCL and SDA pins (right-hand column) are not used, which is easy to get wrong by matching names.
  - Status: resolved.
- **P16. INT1 pad had no pin.** Found in S19; resolved in S19.
  - Symptom: INT1 on the breakout is an empty through-hole pad, so there was nothing to put a jumper on.
  - Cause: the breakout ships with that pad unpopulated.
  - Fix: soldered a header pin into the pad. A loose pin pushed into the hole was ruled out: it would make intermittent contact and show up as flaky interrupts.
  - Status: resolved.

- **P17. Chip ID reads `ff` at probe.** Found in S24.
  - Symptom: `bmi160_spi spi0.0: Chip id not found: ff` on every probe, also on a rebind long after power-on. In this kernel it is only a warning: the probe goes on and the device works. Read later, register 0x00 is `d1`, the BMI160's ID.
  - Cause (likely, not confirmed): the probe reads the ID too soon after its own soft reset. `bmi160_chip_init()` sends the soft-reset command, waits 1 ms, does a dummy read of 0x7F (the CS rising edge that puts the chip back in SPI mode after the reset), then reads the ID. The soft reset returns the chip to I²C mode, and the first reads after it come back as all ones here.
  - Not the chip-select gap of P19: the warning stayed with 2 to 10 µs of chip-select-high time (S29).
  - Status: open, low priority; harmless now. To look at when patching this driver for the FIFO.
- **P18. Board booted the factory U-Boot from the eMMC.** Found in S23; resolved in S23.
  - Symptom: the log showed `U-Boot SPL 2021.01-gb248392d (Jan 04 2023)` instead of the card's U-Boot 2025.01, three boots in a row. That U-Boot found GRUB on the card and booted this project's kernel through EFI anyway, so the system came up normally, but it doesn't read `uEnv.txt`, so the overlay was not applied.
  - Cause: the boot ROM only starts from the SD card if USR is held when power comes on; the first boot had no button, the next two had the wrong button pressed.
  - Fix: hold USR (not RST or PWR) while plugging in power, or hold USR and press RST.
  - Status: resolved. The U-Boot version line is the quick check for which boot loader ran.
- **P19. Streamed samples are wrong after the first channel.** Found in S25; cause found in S28 and S29; fixed in S30; confirmed in S31.
  - Symptom: in the IIO buffer, only the first enabled channel of each sample is right. With X, Y, Z enabled, X is right, the Y slot holds Z's value (0x40xx, about 16,500) and the Z slot holds a nearly constant 0x50xx; only 1 of 3,200 samples looked like a sensor at rest, and Z averaged about 20,000. Streaming Y alone gives the right Y. The same at 100 Hz, so it is not the rate. Single sysfs reads of every channel stay right.
  - Clue: the wrong values are whole registers further on. The Y read returns registers 0x16/0x17 (Z) instead of 0x14/0x15, and the Z read returns 0x1A/0x1B (sensor time byte 2 and STATUS) instead of 0x16/0x17: offsets of 2 and 4 bytes, the data bytes already read in that sample. The driver's addresses are right (scan indexes 7, 8, 9 from base 0x04, two bytes each).
  - Cause: chip-select timing. The driver reads each channel as a separate SPI message, back to back from the interrupt thread. Between messages McSPI releases chip select only briefly, and the BMI160 misses it, so it treats the next read as the rest of the previous burst. Single sysfs reads are milliseconds apart, and one read per sample is 625 µs apart, so they are fine. Shown in S29: adding 2 µs or more of chip-select-high time between transfers fixes it; 1 µs does not. Ruled out along the way: the sample rate (S25), wrong addresses or scan mask in the driver (S25), the wiring (single reads right on every channel). INT1 crosstalk was a suspect, but the fix leaves INT1 untouched.
  - Fix: `spi-cs-inactive-delay-ns = <10000>` in the overlay (S30). The property is in the device tree, not the driver, because it is a timing need of this device on this bus.
  - The BMI160 datasheet (BST-BMI160-DS000-09, rev. 1.0, Table 27) gives no minimum chip-select-high time between transfers, so the 10 µs is set from the measurement, not the datasheet.
  - Status: resolved; confirmed with the built overlay in S31.
- **P20. `KERNEL_DEVICETREE` in the bbappend was ignored.** Found in S22; fix built in S26; confirmed in S31.
  - Symptom: after S22, `/boot/dtb/ti/` still had every BeaglePlay and SK board DTB and overlay, not only the two set in the bbappend.
  - Cause: meta-ti adds its `ti-devicetree-prefix` class through `KERNEL_CLASSES`, which is inherited after bbappends are parsed, so the class's own `KERNEL_DEVICETREE` (every `.dts`/`.dtso` in the kernel source matching `KERNEL_DEVICETREE_PREFIX`) replaced the bbappend's.
  - Fix: also set `KERNEL_DEVICETREE_PREFIX = ""` in the bbappend, so the class is not inherited and the bbappend's list stands.
  - Status: resolved; confirmed on the board in S31.
- **P21. Kernel version now ends in `-dirty`.** Found in S22.
  - Symptom: `6.12.57-ti-g14023e509923-dirty` (kernel files in `/boot`, module directory).
  - Cause: the overlay patch is applied to the kernel's git tree without a commit, and the kernel's version script marks a tree with uncommitted changes as dirty.
  - Status: open, cosmetic; kernel and modules match, so nothing breaks.

- **P22. Samples lost under SD-card read load.** Found in S33.
  - Symptom: in 2 of 5 runs of 60 s with the SD card being read flat out, samples went missing (about 17–27 and 36 per run, roughly 0.03%) and intervals ranged from about 196 to 1,083 µs instead of 618 µs; the other 3 runs lost none. Idle and CPU-loaded runs never lost samples.
  - Cause: not found yet. With one interrupt per sample, a handler delayed by more than about one period means the BMI160's data register is overwritten before it is read. Something in the SD-card I/O path holds off the data-ready interrupt or its thread for up to about 460 µs at times.
  - Fix: the hardware FIFO (S35): the chip holds about 90 ms of samples, so a late handler loses nothing. The data-ready trigger mode still behaves this way, by design.
  - Status: resolved for FIFO mode; 0 lost in 5 of 5 runs under the same load (S39).

- **P23. FIFO timestamps jumped by one watermark of frames.** Found in S37; fix built in S38.
  - Symptom: in 1 of 5 FIFO runs under SD load, one batch of frames was stamped 39.5 ms late and the next batch went back by 38.3 ms; `baseline.sh` counted this as 186 lost samples, but the sample count and time span matched the clean runs. 39.5 ms is 64 frames, one watermark.
  - Cause: the first version stamped frames from the interrupt's time, assuming the FIFO held frames `frame_idx` to `frame_idx + watermark − 1` at that moment. IIO also flushes the FIFO when a reader waits for data (`hwfifo_flush_to_buffer`); a flush between the interrupt and its thread advanced `frame_idx` by about a watermark, so the thread paired the interrupt's time with frames one watermark later, and the driver re-anchored the grid on the wrong time (and back on the next batch).
  - Fix: anchor on the time the FIFO length is read, where the frame count is exact whoever flushes (S38).
  - Status: resolved; confirmed on the board in S39.

## 2026-12-21

### Steps

- **S43.** Changed how the fan is held, before any recording (photo: [fan mount, upright](docs/images/fan-mount-upright.jpg); EXIF stripped, the board's serial sticker blurred). The fan now stands upright, gripped at the bottom of its frame by a spring clamp that rests on the table, instead of lying flat on the half guard (S41). Both faces are now in open air, so the normal state has no blocked airflow and the blocked-intake fault is a clear change.
  - Airflow, checked with the fan running: the exhaust is the face with the motor struts, where the breadboard is stuck (the usual layout for an axial fan); the intake is the other face, which has nothing on it. The blocked-intake fault will be a piece of stiff card taped over that intake face.
  - The guard stays half on, half off, as in S41.
  - Unchanged from S41: the BMI160 breakout sits in the mini breadboard, stuck by its foam backing to the exhaust face; the fan runs from its own USB charger; the jumper wires run in a loop from the board to the breadboard.
  - To keep the same for every recording: where and how hard the clamp grips the frame (its jaws damp some vibration, which is fine as long as it doesn't change). Also check before recording that the breakout is firmly seated, so it can't wobble on its pins, and tape the jumper loop down between board and fan so it can't swing.

- **S44.** Tested the recording tools end to end on the board (SD image, booted with USR held; fan plugged in, off).
  - `tools/serial_put.py` copied `record.sh` intact (md5 on the board matches `expand -t 4` of the repo file). Root's home on this image is `/home/root`, not `/root`, so the first copy to `/root/record.sh` failed; copying to a relative path works.
  - `record.sh 10 test`: 16,000 samples, 0 FIFO overflows. `tools/serial_fetch.py` brought the 96,000 bytes over in 39 s, md5 matching. Values look right: gravity on −Y now that the fan stands upright (|g| = 9.28 m/s²), noise about 0.04 m/s² RMS per axis.
  - Fetch speed is about 4 minutes per recorded minute (30 s recordings take 116 s), not the 2.5 estimated; the note in `serial_fetch.py` is corrected.
- **S45.** First fan recordings and the first spectrum, with `tools/spectrum.py` (Welch, 16,384-point Hann, 75% overlap, at the measured 1617.8 Hz; prints the rotation per 2 s and the power at every order of it; plots with `--png`). 30 s each, 0 overflows, md5 matching. These were made with the first mount and are removed (S46), the fan-off one included (it is redone with the series 2 setup, S50). What still stands:
  - Rotation is about 50 Hz (3,000 rpm), by far the strongest line. Not mains: the fan runs on DC from its USB charger, and a recording started right after switch-on caught the rotation line sweeping up from 41.5 to 45.4 Hz as the fan spun up.
  - So wait a few minutes after switching the fan on before recording; later recordings wait at least 20 s after any change to the block.
  - Every order 1×–16× is present. Blade-pass (11×, about 550 Hz) is clear but weaker than most lower orders.
  - Lines at about 520, 620 and 770 Hz are orders above Nyquist folded back (→ P24).
- **S46.** Setup trials: normal and partly blocked recordings (intake partly covered with taped plastic) with the first mount, the fan in a spring clamp that shifted whenever the cover went on or off. The recordings are removed; what they showed led to the rework in S47:
  - The order amplitudes and the overall RMS followed how the fan sat in the clamp, not the block: between two normal recordings with only the clamp shifted, 1× changed 18× and 2× over 100×.
  - So the mount must not change between recordings, and the block must go on and off without touching the fan.
- **S47.** Reworked the setup so the clamp stays put and the block goes on and off without moving the fan; no blade contact. Series 2 (`data/rec/s2-*`) is everything recorded with this setup. Recordings are 30 s unless noted, made at least 20 s after any change to the block, with 0 overflows and md5 matching after the fetch.
  - Photo of the setup with the intake blocked: [fan mount, blocked](docs/images/fan-mount-blocked.jpg) (EXIF stripped, the board's serial sticker blurred). The spring clamp grips the bottom of the frame and rests on the table edge. The intake faces the camera; the BMI160 breadboard is on the exhaust face behind it. The block is part of an index card, hung from a strip of tape at the top of the frame, covering about half the intake. Putting it on or taking it off touches only the card and tape; the frame is steadied by hand, the clamp left alone.
- **S48.** Recorded 5 min from switch-on, `s2-normal-cold-long` (480,000 samples, 0 overflows, md5 matching after a 19 min serial fetch). The fan had been off about 1 h (hence the name; it matters, see S49). Recording started with the fan off, the user switched it on within the first 5 s, intake open.
  - Speed (peak of a zero-padded FFT, 10 s windows): 40.8 Hz in the first 10 s, 47.1 at 40–50 s, 49.9 at 90–100 s, then 50.6–51.2 Hz from about 130 s on.
  - The airflow noise (median PSD over 300–420 Hz, x+y+z, per 5 s window; see S50 and S51) rises with it: 1.1–1.2e-5 (m/s²)²/Hz for the first 30 s, 1.7e-5 at about 65 s, 1.9–2.0e-5 at 130–160 s, then 2.0–2.4e-5 from about 190 s on, the range of the warm normal recordings (S50).
  - Total RMS barely moves (0.25–0.27 m/s²), so the spin-up shows in speed and airflow noise, not in overall level.
- **S49.** Recorded a warm switch-on for comparison, `s2-normal-warm-start` (4 min, 384,000 samples, 0 overflows, md5 matching). The fan had run about 35 min, then was off 30 s or less. Recording started with the fan off (no rotation line for the first 10 s, so it had stopped), then the user switched it on. Per 5 s window:
  - Speed: 50.3 Hz in the first full window after switch-on, a dip to 49.3–49.5 Hz at 25–55 s, back to 50.0 Hz by about 75 s and 50.2–50.6 Hz after. No slow climb from 41 Hz as in S48.
  - Airflow noise: 2.2e-5 right after switch-on, down to 1.6–1.8e-5 during the speed dip, 1.9–2.0e-5 from 60 s, 2.0–2.4e-5 from about 100 s.
  - So the slow 100 s spin-up in S48 came from the hour off, not from every switch-on. A warm start still has a smaller dip in the first minute (→ P25).
- **S50.** Recorded a session of normal and blocked in turns on one mount, with the fan warm (it had been running for over an hour): `s2-eve-normal-1`, `s2-eve-blocked-1`, `s2-eve-normal-2`, `s2-eve-blocked-2`, `s2-eve-normal-3`, `s2-eve-blocked-3`, `s2-eve-normal-4`, then `s2-eve-fan-off` with the fan switched off. Plot: [mean spectrum per state](docs/images/spectrum-s2-eve.png). Per 5 s window:

    | Recording | Speed (Hz) | Rotation peak, 1e-3 (m/s²)²/Hz | Airflow noise 300–420 Hz, 1e-5 (m/s²)²/Hz | Blade-pass (11×) peak, 1e-5 |
    |---|---|---|---|---|
    | `s2-eve-normal-1` | 50.49–50.62 | 14.4–14.5 | 2.11–2.32 | 2.7 |
    | `s2-eve-normal-2` | 50.55–50.61 | 18.7–19.3 | 1.95–2.14 | 3.5 |
    | `s2-eve-normal-3` | 50.60–50.75 | 15.3–15.7 | 2.09–2.30 | 3.4 |
    | `s2-eve-normal-4` | 50.59–50.74 | 15.7–16.0 | 2.09–2.26 | 3.7 |
    | `s2-eve-blocked-1` | 51.86–51.95 | 17.3–17.6 | 1.48–1.59 | 6.2 |
    | `s2-eve-blocked-2` | 51.98–52.12 | 13.3–13.6 | 1.43–1.61 | 8.8 |
    | `s2-eve-blocked-3` | 51.83–51.85 | 14.8–15.2 | 1.48–1.58 | 7.0 |

  - The mount held through the card swaps: the four normal recordings are within 0.4 dB of their mean in each of 16 equal-width bands over 5–809 Hz (median PSD per band), their speed within 0.3 Hz. The user notes that taking the card off sometimes moves the fan slightly; the spread of the rotation peak (14–19 normal, 13–18 blocked) may come from that.
  - With the block: the airflow noise drops in every window (the quietest normal window is 1.21× the loudest blocked one); the band at 306–357 Hz drops 2.3–2.5 dB and 357–407 Hz 1.0–1.4 dB, while 156–206 Hz rises 1.5–2.0 dB. The likely reading: the 300–420 Hz noise is airflow noise from the blades, and less air through the fan means less of it.
  - Blade-pass rises with the block (6.2–8.8 against 2.7–3.7). The speed goes up 1.2–1.4 Hz in all three pairs; less air to move means less load on the motor, which is the likely reason (not tested).
  - The rotation peak doesn't separate the states: 13–18 blocked against 14–19 normal. This is the baseline's feature (README), so the baseline is expected to miss the block.
  - RMS: 0.13 / 0.13 / 0.19 m/s² on X / Y / Z normal, 0.16–0.18 / 0.13–0.15 / 0.19–0.21 blocked. Fan off: 0.04 / 0.04 / 0.05 m/s², the sensor's own noise.
- **S51.** Wrote the blocked-intake detector, `tools/detect.py` (PC version). Per window (5 s default): Welch PSD, 1,024-point Hann, 50% overlap, in (m/s²)²/Hz, summed over x, y, z; then
  - `fan off` if the strongest peak in 40–60 Hz is less than 30× that band's median (no rotation line);
  - `blocked` if the median PSD over 300–420 Hz is below the threshold, 1.77e-5 (m/s²)²/Hz;
  - `normal` otherwise.
  - Tested on S50 with `--evaluate`, which sets the threshold from the recordings (geometric mean of the quietest normal and loudest blocked window) and checks it by leaving one pair out at a time: 30/30 five-second windows right, the left-out threshold 1.77–1.83e-5 each time. With 2 s windows 82/84; with 1 s windows the states overlap, 161/174. `s2-eve-normal-4`, not in any pair, is `normal` in every window.
  - `s2-eve-fan-off`: every window `fan off`, rotation peak 1–2× the band median against 1,100 and up with the fan running. Its airflow noise is 6.8–7.4e-6, below the blocked threshold, so the fan-off check has to come first, as it does.
  - On the switch-ons: `s2-normal-cold-long` (S48) is `blocked` for 5–80 s after switch-on and on and off until 110 s, `normal` after that. `s2-normal-warm-start` (S49) is `blocked` in 5 windows at 25–55 s (noise 1.62–1.74e-5). See P25.
  - Not yet tested on another day, at another temperature or with a different amount of blocking, and not yet on the board.

- **S52.** Recorded a switch-on after a long rest, 30 min, `s2-eve-cold-long` (2,880,000 samples, 0 overflows). The fan had been off 1 h since `s2-eve-fan-off`; recording started with the fan off, the user switched it on within the first 5 s from a distance, intake open, nothing touched during the hour or the run. The whole 17 MB would take about 2 h over serial, so the first 5 min and 30 s slices at 7, 10, 15, 20, 25 and 29 min were cut on the board with `dd` and fetched (`data/rec/s2-eve-cold-long-*s.bin`, offsets and md5 in `s2-eve-cold-long-slices.txt`, all matching). A check recording, `s2-eve-check-1`, followed 62 min after switch-on with the fan still running.
  - Spin-up (10 s windows): 36 Hz in the first 10 s, 45 Hz at 30 s, 49.4 Hz at 90 s, 50.0 Hz at 110 s, 50.4 Hz from 140 s. As in S48 (41→50 Hz in 100 s). The airflow noise rises from 0.9e-5 to 2.0e-5 by about 110 s and stays in the warm normal range after.
  - Rotation peak (1e-3 (m/s²)²/Hz): 125–150 during the spin-up, about 70 at 2–3 min, 66 at 5 min, 64–66 at 7–15 min, 57–63 at 20 min, 43–57 at 25 min, 56–57 at 29 min, 46–53 at 62 min. Before the hour off it was 14–19 (S50). So it was already high in the first seconds of running and falls only slowly. → P26.
  - Everything else matches S50's normal recordings: the 16 bands within 0.7 dB of their mean from 7 min on, blade-pass 3.0–4.5e-5, speed 50.5–50.9 Hz (51.3 Hz briefly at 25 min). At 62 min the speed was 51.0–51.2 Hz and the airflow noise 1.77–1.94e-5, a little lower; `detect.py` still says `normal`, right at its threshold.
- **S53.** PC check of the autoencoder, `tools/ae_check.py` (numpy only; no ML libraries installed yet). Input per window: the Welch PSD of `detect.py`, reduced to 16 equal-width bands over 5–809 Hz by the median inside each band (skips the fan's order lines), log10, centered on the training mean and kept in dB. Model: dense 16 → 16 → 4 → 16 → 16, tanh, Adam on mean squared reconstruction error; score = reconstruction error. Evaluation leaves one of the four S50 normal recordings out at a time and trains on the other three; the model never sees blocked, fan-off, spin-up or restart windows. The alarm threshold comes from normal data only: the highest score each training recording gets from a model trained on the other two, times a margin. (The highest score on the model's own training windows is far below any new recording, so it can't be the threshold.) The rotation-peak baseline gets the same treatment: the highest training peak times the same margin.
  - Margin 1, 5 s windows, seeds 0–3: **60/60 blocked windows caught, 1–4/20 false alarms on held-out normal windows**. The baseline: 5/60 caught, 5/20 false alarms. Held-out normal scores reach 0.07–0.15, blocked at least 0.49. With 2 s windows 163/168 caught, 2/56 false alarms; with 32 bands, band means instead of medians, or bands scaled by their training spread, also 60/60.
  - After the restart (S52, 41 windows from 7 min on, the 62 min check included): the autoencoder scores at most 0.15–0.29, but at margin 1 that is over the threshold in 15–31 of 41 windows. The baseline flags 41/41, since the rotation peak is 3–4× its training range.
  - **Margin 3: 0/20 false alarms, 60/60 caught, 0–1 of 41 restart windows flagged, in every seed.** The baseline at margin 3: 0/60 caught, 22–38/41 restart windows flagged. Margin 2: 0/20, 60/60, 0–9/41. The margin was picked after seeing the restart windows, which are normal data, not the blocked ones; blocked scores sit about 4× above the threshold at margin 1, so margin 3 leaves little room for a lighter block. Not yet tested.
  - Band means fail after the restart: they follow the order lines, so every restart window scores far above the threshold (1.6–3.5 against 0.28, margin 1; blocked 4.5–5.3), and no margin separates them from the blocked ones by much. Scaling by the training spread works but with less room (restart up to 5, blocked from 10).
  - Spin-ups still raise alarms (P25): at margin 3, 11–14 of 37 windows in the first 190 s of `s2-normal-cold-long` and 4 of 17 in the first 100 s of `s2-normal-warm-start`. In the first 5 min of S52 the score is above 1 until about 45 s and mostly 0.1–0.3 after 70 s.
  - Adding the settled parts of S48 and S49 to the normal data (`--normals all`) breaks it: 1–8/90 blocked caught. A few single windows there score 1–4 (S48 at about 190 s; S49 at 165–180 s), well after the spin-up, and the threshold grows to cover them. Nothing like them shows in S50 or S52; for the S49 ones see P27 (S54), the S48 one is unexplained.

- **S54.** Restart tests for P26, nothing touched, the fan switched from a distance. First 30 s with the fan running (about 1¾ h since the S52 switch-on), `s2-eve-restart-0`; then three times: fan off, about 30 s until it stopped, on, 2.5 min wait, 30 s recording (`s2-eve-restart-1`, `-2`, `-3`). All 0 overflows, md5 matching. Rotation peak per 2.5 s, 1e-3 (m/s²)²/Hz:

    | Recording | Rotation peak | Speed (Hz) |
    |---|---|---|
    | `s2-eve-restart-0` | 47, 40, 8, 18, 26, 33, 33, 33, 36, 37, 37 | 50.8 |
    | `s2-eve-restart-1` | 66–69, then 40 in the last 2.5 s | 50.4 |
    | `s2-eve-restart-2` | 47–49 | 50.5–50.7 |
    | `s2-eve-restart-3` | 18–19 | 50.6–50.7 |

  - Each start settles on a different level, from the warm set's 19 (S50) to the 68 seen after the hour off (S52), and while running the level now and then changes within a few seconds. Speed, airflow noise and the 16 bands stay at S50's normal levels (within 0.8 dB) in all four. → P26.
  - `tools/ae_check.py` now scores these restarts too (56 restart windows with S52's). At margin 3, seeds 0–3: autoencoder 0–1 of 56 flagged per left-out recording, still 0/20 false alarms and 60/60 blocked caught; rotation-peak baseline 27–46 of 56 flagged and 0/60 blocked caught.
  - One window of `s2-eve-restart-0` (10–15 s) scores 1.55, above the threshold; there the 5–55 Hz band is 4.7 dB above S50's normal mean while the rest stays within 0.5 dB. It was recorded about when the user was typing on the laptop, which stands on the same table as the fan. → P27.

### Problems

- **P24. Orders above Nyquist fold back into the spectrum.** Found in S45.
  - Symptom: lines at about 520, 620 and 770 Hz that are not multiples of the 49.9 Hz rotation of that recording.
  - Cause: aliasing. The sensor samples at 1617.8 Hz, so Nyquist is 809 Hz, and its accel filter in normal mode does not cut everything above that. 17× (848 Hz) folds to 770 Hz, 20× (998 Hz) to 620 Hz, and 22× (1,097 Hz, twice blade-pass) to 520 Hz.
  - Effect: a fault that shows above 809 Hz (twice blade-pass and up) still appears, but at a folded frequency, and can land near a real order. Rotation and blade-pass themselves are below Nyquist.
  - Status: open, known. Options if it matters: the BMI160's highest accel rate is 1600 Hz, so no faster sampling; label folded lines when reading spectra, or check whether its filter setting (`acc_bwp`) can cut more.
- **P25. After a switch-on the fan can look like a blocked intake for up to a minute or more.** Found in S48, checked against a warm start in S49.
  - Symptom: after about 1 h off (S48), `detect.py` calls the running fan `blocked` for 5–80 s after switch-on and now and then up to 110 s (S51). After a short stop with the fan warm (S49), 5 windows of 5 s at 25–55 s, just under the threshold.
  - Cause: from cold the fan comes up to speed slowly (41 Hz to 50 Hz over about 100 s); warm it reaches 50 Hz at once, then dips to about 49.4 Hz for half a minute. The expectation that every start looks the same was wrong (S49). Slower blades presumably move less air (not tested), so the 300–420 Hz airflow noise starts at blocked levels (1.1e-5) and only reaches the warm normal range after about 3 min. The blocked intake lowers the same feature, so the two look alike.
  - Effect: any detector built on airflow noise, the autoencoder included if it learns this feature, will give false alarms after a switch-on, for over a minute from cold. Speed tells them apart: during spin-up it is below 50 Hz and climbing, while the block raised it to about 52 Hz (S50).
  - Status: fix decided 2026-12-22, not yet built: the board program holds verdicts for about 3 min after the rotation line appears (Next). Giving the model the speed as well is kept as a later option. Leave the spin-up out of the normal training data, or train on it on purpose, but don't mix it in unnoticed.

- **P26. The rotation peak changes up to 4× between runs of the fan, with nothing touched.** Found in S52, cause narrowed down in S54.
  - Symptom: before the hour off the rotation peak was 14–19e-3 (m/s²)²/Hz (S50); after it about 70e-3, falling slowly to 46–53e-3 over an hour (S52). After three quick restarts it settled at 68, 48 and 19e-3, steady within each 30 s, and while running it sometimes jumps within a few seconds (S54). Bands, speed and airflow noise don't change with it.
  - Cause: the fan itself, most likely. Nobody touched the setup during S52 or S54, the fan is switched from a distance, and each restart lands on a different level, which a frame slowly settling in the clamp would not do. The rotation peak comes from the rotor's imbalance; a rotor sitting slightly differently in its bearing from run to run (a small sleeve-bearing fan has some play) would change it like this. Not confirmed beyond that.
  - Effect: any fixed threshold on the rotation peak false-alarms after some restarts: the rotation-peak baseline flags 27–46 of 56 restart windows at margin 3 (S54). The autoencoder works on band medians, which skip the order lines, and mostly ignores it. An added imbalance, the planned second fault, shows in the same rotation line, so it would have to stand out against a 4× spread that the fan produces on its own.
  - Status: cause understood well enough to work with; open as a limit on the baseline and on the imbalance fault.
- **P27. Typing on the fan's table shows up as a burst of 5–55 Hz vibration that the autoencoder flags.** Found in S54.
  - Symptom: single 5 s windows score 1.5–3.8, far above the threshold, with the 5–55 Hz band 4.7–7.2 dB above normal and the other bands near normal: one in `s2-eve-restart-0` (S54) and three at 165–185 s in `s2-normal-warm-start` (S49), the windows that broke `--normals all` in S53.
  - Cause: something brief reaching the sensor through the table. The laptop stands on the same table as the fan, and the S54 window was recorded about when the user was typing. The S49 windows are not tied to anything, so typing is the likely cause there too, not confirmed.
  - Effect: false alarms on single windows, and normal training data that contains such bursts pushes the threshold up until the blocked intake falls under it (S53).
  - Seen again in S56: three windows of the day's normal recordings with the 5–55 Hz band 3–7 dB up, the laptop on the fan's table but no typing remembered. So the cause is not known: typing is not confirmed, and anything reaching the table may do it. One guess, not checked: the room's HVAC, which turns on and off.
  - Checked in S57: with the laptop and everything else off the table, 20 windows show no bursts (5–55 Hz within 0.4 dB of S50) and none is flagged at margin 3. This points to things on or touching the table, but the HVAC didn't come on during S57, so it remains possible; neither is pinned down.
  - Status: open. Keep the laptop off the fan's table, and nothing else touching it, while recording; leave the S49 burst windows out of training. For the board program, a verdict that needs two windows in a row would ignore single bursts, but not the three in a row of S56.

## 2026-12-22

### Steps

- **S55.** Recorded the second fault, blade rub, with the series 2 mount unchanged (S47). The board first came up from the eMMC and was restarted with USR held (P18); fan warm (about 10 min running), recordings 30 s, at least 20 s after each change, 0 overflows, md5 matching.
  - The rub: a piece of cut zip tie, about 4 mm wide, slid all the way in through a gap in the half guard on the intake face and pulled all the way out again, the frame steadied by hand each time. It lies flat across the whole frame opening with its toothed side toward the blades, which strike its flat face; how much of each blade it touches is not known. With it in, the fan gives a loud buzz. A cut index card was considered first and dropped: wider, so it would also block the intake (S50) and mix the two faults. No visible wear on the tie after the session.
  - Trial pair first, `s2-rub-trial-normal` then `s2-rub-trial-rub`, then the series with the tie still in: `s2-rub-1`, `s2-rub-normal-1`, `s2-rub-2`, `s2-rub-normal-2`, `s2-rub-3`, `s2-rub-normal-3`. The laptop stayed on the fan's table (→ P27).
  - Per 5 s window, bands as 16 equal-width medians over 5–809 Hz against the mean of the four normal recordings of the day:

    | Recording | Speed (Hz) | Rotation peak, 1e-3 (m/s²)²/Hz | Blade-pass (540–590 Hz) peak, 1e-5 | Bands vs normal (dB) |
    |---|---|---|---|---|
    | `s2-rub-trial-normal` | 50.9–51.2 | 9–10 | 3.4–6.3 | −1.4 to +1.0 |
    | `s2-rub-normal-1` | 50.1–50.3 | 14–15 | 7.6–9.5 | −0.9 to +0.1 |
    | `s2-rub-normal-2` | 50.5–51.0 | 7–8 | 4.9–7.3 | −1.6 to +0.3 |
    | `s2-rub-normal-3` | 50.7–51.3 | 7–8 | 6.7–7.5 | −0.3 to +3.1 |
    | `s2-rub-trial-rub` | 52.4–52.5 | 12 | 600–820 | +0.9 to +16.2 |
    | `s2-rub-1` | 52.0–52.2 | 13–14 | 1,100–1,700 | +0.4 to +13.9 |
    | `s2-rub-2` | 50.9–51.3 | 7–9 | 2,100–4,000 | +7.1 to +19.4 |
    | `s2-rub-3` | 52.5–52.6 | 7 | 620–1,000 | +1.3 to +14.9 |

  - The mount held: the normal recordings agree within about 1 dB in every band except 5–55 Hz (bursts, see S56), and the day's normal mean is within 0.7 dB of S50's above 55 Hz (−1.5 dB at 5–55 Hz). The rotation peak stayed at S50's level (7–15e-3), no jump as in P26.
  - The rub raises every band, most above 400 Hz, and makes blade-pass 100–500× stronger. Its strength changes between insertions although the buzz sounded the same (→ P28).
  - The speed rose 1.4–1.9 Hz with the tie in, as with the block (S50), except in `s2-rub-2`, the strongest rub, where it stayed in the normal range. Not explained. The 300–420 Hz airflow noise can't show whether the tie also blocks air: the rub's broadband noise raises it 2–10× (so `detect.py`, which looks for a drop there, calls every rub window `normal`).
- **S56.** Scored the day's recordings with the autoencoder of S53 trained on S50's four normal recordings only (threshold from them by leave-one-out, as in S53; 5 s windows, seeds 0–3). This is also the first test of the model on another day.
  - Rub: **20/20 windows caught** in every seed and at margin 1 and 3; scores 52–196 against a threshold of 0.10–0.15 (margin 1). The rotation-peak baseline: 0/20.
  - The day's normal windows: 5/20 flagged at margin 3 (10–12/20 at margin 1), the baseline 0/20. Three are bursts in the 5–55 Hz band with the rest within about 1 dB of S50: the first 5 s of `s2-rub-normal-1` (+5.2 dB, score 2.2) and 5–20 s of `s2-rub-normal-3` (+3.2, +6.6, +7.3 dB; scores 0.9–4.0). → P27. The other two are the first two windows of `s2-rub-trial-normal`, with +1.2 to +2.5 dB at 256, 557 and 758 Hz; not explained.
  - The rest of the day's normal windows score 0.05–0.22, many of them above the margin 1 threshold: the day-to-day spread is larger than the spread within S50, which margin 3 covers here.
  - Script for this check: not committed (a few lines on top of `tools/ae_check.py`); to be folded into it when the training set is redone.
- **S57.** Recorded normal running with the laptop, and everything else, off the fan's table (P27). Mount unchanged (S47); the fan had been running for hours; nothing touched during the recordings. Four 30 s recordings back to back, started 20 s after the table was cleared: `s2-kboff-normal-1` to `-4`. 0 overflows, md5 matching.
  - Scored as in S56 (autoencoder trained on S50's four normal recordings, 5 s windows, seeds 0–3): **0/20 windows flagged at margin 3** in every seed; at margin 1, 1–13/20 depending on the seed, with scores 0.05–0.18 against thresholds of 0.10–0.15, the same day-to-day spread as S56.
  - No bursts: the 5–55 Hz band stays within −0.4 to +0.2 dB of S50's normal mean in every window, and the other bands within −0.6 to +0.9 dB. The rotation peak is 8.0–8.5e-3 in every window (S50's highest: 19.3e-3).
  - Nothing happened in the room during the recordings, and the HVAC didn't come on (user).
  - So with the table clear, the false alarms of S56 don't appear (→ P27). But since the HVAC stayed off, it is not ruled out; four recordings, about 2 min, are too few to rule out any cause from outside the table.


- **S58.** Trained the model for the board and exported it to ONNX, float and int8: `tools/train.py` (run with `.venv/bin/python`; the venv adds `onnx` 1.24 and `onnxruntime` 1.32 to the system numpy, no torch). Outputs in `model/`: `ae.onnx` (17 KB), `ae_int8.onnx` (25 KB; bigger than the float file because the quantize/dequantize scales outweigh the saving on weights this small), `ae.json` (threshold and feature settings for the board program).
  - Features and model as in S53: 5 s windows, 16 band medians over 5–809 Hz, log10, dense 16 → 16 → 4 → 16 → 16 trained in numpy. The ONNX graph takes the 16 log10 band medians and returns the score, with centering, scaling and the error inside it, so the board computes only the PSD, the medians and log10.
  - Training data: settled normal running from two days with no known table bursts, S50's four recordings and S57's four (40 windows). Everything else is unseen test data. Threshold as in S53: each training recording scored by a model trained on the other seven, the highest score times 3 → **0.467**.
  - Five models from seeds 0–4, their scores averaged: one model alone gives a threshold anywhere from 0.50 to 0.89 depending on the seed (→ P30).
  - Results of the final model on unseen windows (flagged / total; the rotation-peak baseline with threshold 3 × the highest training peak alongside):

    | Test set | Expected | Autoencoder | Rotation peak | Scores |
    |---|---|---|---|---|
    | Normal, other day (S55 normals) | normal | 5/20 | 0/20 | 0.07–3.5 |
    | Normal, settled after switch-on (S48, S49) | normal | 4/48 | 0/48 | 0.04–3.3 |
    | Normal, after restarts (S52, S54) | normal | 0/56 | 27/56 | 0.05–0.3 |
    | Spin-up after switch-on (S48, S49) | normal | 15/54 | 0/54 | 0.04–12.3 |
    | Blocked intake (S50) | fault | **15/15** | 0/15 | 0.61–1.1 |
    | Blade rub (S55) | fault | **20/20** | 0/20 | 53–196 |
    | Fan off (S50) | fan off | 5/5 | 0/5 | 5.5–6.0 |

  - The false alarms are the known ones: the 5–55 Hz bursts and the two unexplained `s2-rub-trial-normal` windows (S56, P27), the bursts in S49 and the single S48 window (S53), and the spin-ups, which the board program won't judge (P25). Fan off is handled before the model, by the missing rotation line.
  - Little room for a lighter block: the lowest blocked score is 1.3× the threshold (Next).
  - The float ONNX model matches numpy within 2e-7. The int8 model (static, QDQ, the four matrix multiplies of each model quantized, calibrated on the training windows) gives scores typically within 2% of float, at most 7% on blocked windows and 21% on a spin-up window, whose input lies outside the calibration range. Its verdicts match on all 218 test windows. A first int8 export flagged nothing (→ P29).

- **S59.** Added ONNX Runtime to the image. TI's `meta-arago-extras` layer has the recipe (1.20.1), so `kas.yml` adds `meta-arago` and `meta-openembedded` (`meta-oe`, `meta-python`, `meta-networking`, which it depends on) and `meta-ti-extras`, all pinned to commits. `vibmon-image` installs `onnxruntime` and leaves 512 MB free on `/` (`IMAGE_ROOTFS_EXTRA_SPACE`) for recordings and the board program.
  - ONNX Runtime 1.20.1 needs abseil 20240722. `meta-arago-extras` upgrades abseil to it only for TI's own `arago` distro, and this image uses `poky`, so `meta-vibmon` applies the same upgrade with a `bbappend`.
  - `meta-vibmon` carries its own copy of the onnxruntime recipe without the unit tests and Python bindings, and TI's copy is masked (→ P32).
  - Build: the first try ran the PC out of memory (→ P31) and the second filled the disk (→ P32). The third, with the trimmed recipe, finished: 7822 tasks, all succeeded. The image manifest lists `onnxruntime` 1.20.1 and `onnx` 1.16.1 with their runtime dependencies (protobuf 4.25.8, re2, abseil 20240722). The package holds `libonnxruntime.so.1.20.1`, 13 MB. The image is 36.5 MB as `.wic.xz`, 1.0 GB written out.
- **S60.** Flashed the S59 image (5.0 s with `bmaptool`) and booted it from the card. The recordings left on the board were dropped: all but `s2-eve-cold-long` had been fetched already, and of that one the slices in `data/rec/` hold everything the analysis uses (S52). On the board: `/` is 785 MB with 638 MB free (was 5.7 MB), `/usr/lib/libonnxruntime.so.1.20.1` is there, and the dynamic loader resolves all 59 of its libraries with none missing. The sensor came up as before (`iio:device0`, with the usual P17 warning). The library is only checked for loading so far; nothing runs the model on the board yet.

- **S61.** Wrote the board program, `src/vibmon.c`, and its recipe (`meta-vibmon/recipes-apps/vibmon`), which installs it with `model/ae_int8.onnx`, `model/ae.json` and three test recordings (`s2-rub-normal-1`, `s2-eve-blocked-1`, `s2-rub-1`) in `/usr/share/vibmon`. It sets up the FIFO as `record.sh` does (or reads a recording with `-f`), computes each 5 s window's 16 log10 band medians of the Welch PSD as `train.py` does, runs the model through ONNX Runtime's C API (one thread) and prints the verdict, score, rotation peak and the rotation-peak baseline's verdict, with the time taken by each. It reads its settings from `ae.json` and watches the kernel log for FIFO overflows. "fan off" when the rotation line is missing (as `detect.py`); after a switch-on (a fan-off window, then the line) it prints "waiting" for 180 s instead of a verdict (P25). At start the fan is taken to be settled.
  - On the PC, built without ONNX Runtime: its features match `ae_check.py`'s to within 7e-7 (float32 rounding) on 8 recordings, 149 windows, fan off, spin-ups, blocked and rub included. On a fan-off recording followed by a switch-on, it held verdicts for the 36 windows (3 min) after the line appeared.
  - Built (7841 tasks, 35 rerun, no warnings), flashed and booted. On the board, the three test recordings give the same scores as the int8 model in Python on the PC, to three decimals, in all 15 windows: `s2-rub-normal-1` 1.975 (the known burst window, S56), then 0.08–0.17; blocked 0.71–1.09, all flagged; rub 96–113, all flagged. The baseline flags none.
  - Cost per window on the A53: features 6.3 ms, model 1.2–1.4 ms (7.6 ms for the first run). Memory: 28 MB maximum resident.
  - Live, with the fan off: 12 windows over 60 s, all "fan off" (rotation peak 2.7–3.8e-5), 0 FIFO overflows, CPU 0.29 s user + 0.97 s system over the 60 s (about 2% of one core, mostly reading the FIFO). Not yet run live with the fan on.

- **S62.** Ran `vibmon` live with the fan on, 6 min (72 windows) each, mount unchanged (S47). 0 FIFO overflows in both runs; features 6.4 ms and model 1.4 ms per window; CPU 0.7–0.8 s user + 5.6 s system over 360 s (1.8% of one core); 28 MB maximum resident.
  - Run 1, laptop on the fan's table (P27), fan switched on more than a minute before the start, so no fan-off window and no hold: the first two windows were flagged (1.9, 10.6; the end of the spin-up, rotation 49.0 Hz), then 0.06–0.35, except 120–125 s, flagged at 1.8 and 2.1 (→ P33). The baseline flagged none.
  - Run 2, laptop moved off the table, started with the fan off: 2 "fan off" windows, the user switched the fan on, then "waiting" for 36 windows (180 s) while the rotation line climbed from 45.8 to 50.6 Hz. During the hold the spin-up scored up to 10.9, with 3.1 as late as 75 s, and 0.06–0.16 from 80 s on. After the hold, 34 windows: 32 normal (0.07–0.44), and 295 s and 305 s flagged at 0.85 and 1.78 (→ P33). The baseline flagged none.
  - The hold works and is long enough: the spin-up scores stayed above the threshold until 75 s here. At start the program takes the fan to be settled, so started during a spin-up it judges the spin-up (run 1).

- **S63.** Repeated S62's run 2 in case anything had been disturbed: laptop off the table, started with the fan off, fan switched on from a distance, nothing touched. 2 "fan off" windows, then 36 "waiting" (spin-up scores up to 1.46; rotation already at 49.0 Hz in the first window, 50.6 Hz from 60 s), then 34 settled windows, **all normal** (0.06–0.17). The rotation peak stayed within 8.7–9.4e-3 throughout; it did not drop as it did with each false-alarm pair in S62 (P33). Baseline 0 flagged, 0 FIFO overflows, same timings and CPU as S62.

- **S64.** Changed `vibmon` (P33): a column that reads ALARM once 3 windows in a row are FAULT (`-a` to change), with each window's own verdict and score still printed and counted; `-v` adds the 16 model inputs to every line; reading the sensor, it now holds for 180 s from the start as well, as after a switch-on (`-w 0` for no hold; a recording read with `-f` still starts settled); the summary's feature time now averages over every window. On the PC the features are unchanged (within 7e-7). Built (34 tasks rerun, no warnings), flashed, booted.
  - Test recordings on the board: the same scores as S61; `s2-rub-normal-1`'s burst window stays a single FAULT with no ALARM; blocked and rub raise ALARM from their third window (15 s).
  - Live, laptop off the table, started with the fan off, then switched on: 3 "fan off" windows, 36 "waiting" (spin-up up to 5.9), then 33 settled windows, all normal (0.06–0.17), no ALARM. Rotation peak steady at 7.0–7.5e-3. 0 FIFO overflows; features 6.4 ms, model 1.4 ms, CPU 0.84 s user + 5.5 s system over 360 s, 28 MB.
  - Applied to S62, the rule gives no ALARM either: run 1's pair is only 2 in a row and run 2's are not consecutive. The hold from the start was checked on the PC only; live, the fan was off at start.

- **S65.** Ran each fault live on the board with `vibmon -v -w 0` (fan running and settled since S64, laptop off the table, mount unchanged since S47), 60 s (12 windows) per state, started about 20 s after each change: the blocked intake (index card taped over part of the intake, as S50), then the blade rub (zip tie slid into the guard gap to the stop, as S55), then normal again with both removed. The outputs of S62–S65 are saved in `data/live/`.

    | State | Model FAULT | ALARM from | Scores | Baseline FAULT | Rotation |
    |---|---|---|---|---|---|
    | Blocked intake | 12/12 | 15 s | 0.49–1.00 | 0/12 | 50.6 Hz |
    | Blade rub | 12/12 | 15 s | 40–85 | 0/12 | 52.1 Hz |
    | Normal after | 0/12 | none | 0.11–0.26 | 0/12 | 50.6 Hz |

  - The blocked margin is as small live as in S58: the lowest blocked window is 1.06× the threshold (Next). The rub is 86× and up.
  - 0 FIFO overflows; features 6.4 ms, model 1.4–1.5 ms per window; CPU about 1.3 s per 60 s (2% of one core); 28–29 MB maximum resident.

- **S66.** Ran `vibmon -v -w 0` for 60 min (720 windows) on settled normal running, fan on since S65, laptop off the table, nothing touched, mount unchanged (S47). Output in `data/live/s66-long-normal.txt`.
  - Model: 3 of 720 windows flagged (0.42%), at 240 s, 245 s and 1655 s (0.58, 0.98, 0.66); **0 ALARMs**. Scores otherwise 0.04–0.45, median 0.13. Baseline: 0 flagged.
  - The flagged windows, against each band's median over the run: 240–245 s, the 5–55 Hz band up 2.2 then 4.0 dB (and 155–206 Hz up 1.9 dB), the signature of the table bursts of P27; 1655 s, a rise of 1–2 dB in four bands between 256 and 809 Hz, nothing below. Both last one or two windows.
  - The rotation peak (median 5.9e-3) dropped below 5.45e-3 in 14 windows, two of them flagged; the other 12 scored at most 0.17. So a drop in the rotation peak does not bring a false alarm by itself (P33).
  - 0 FIFO overflows; features 6.4 ms, model 1.4 ms; CPU 5.8 s user + 55.7 s system over 3600 s (1.7% of one core); 28 MB.

- **S67.** Rewrote the README: what the project is, its results (live detection, PC test set, cost on the board, FIFO against one interrupt per sample, the reference threshold), its limits, how it works, and how to build, flash, run and train. Every number is from this log. While checking them, found that S62–S64 hold 171 settled windows, not 135 as first written in P33 (corrected there).

### Problems

- **P28. The rub's strength changes from one insertion to the next.** Found in S55.
  - Symptom: with the zip tie slid all the way in each time and the same buzz by ear, the bands rose 7–19 dB in `s2-rub-2` but 1–15 dB in `s2-rub-3`, and blade-pass varied 6×.
  - Cause: not known. Likely how the tie sits in the guard gap (angle, twist, how far it bows toward the blades), which sliding it in to the stop doesn't fix.
  - Effect: the rub is one fault at a spread of strengths, not one level. All four are far above the autoencoder's threshold (S56), so detection is unaffected; it matters for any claim about how light a rub can be caught.
  - Status: open. A lighter rub, with the tie pulled partly back, would test how much margin there is.
- **P29. The first int8 model flagged nothing, faults included.** Found in S58.
  - Symptom: the int8 export scored every window, blade rub included, no higher than the normal training windows (at most about 0.012), so 0 windows were flagged; the float model flagged all faults.
  - Cause: static quantization fixes each tensor's range from the calibration data, normal windows only. First the score output itself was quantized, so it saturated at the highest training score. With only the matrix multiplies quantized it still missed most faults: the scaled input is clipped to its normal range before the first matrix multiply, and the error was computed against that same clipped tensor, so the part of a fault outside the normal range dropped out of the error.
  - Fix: quantize only the matrix multiplies, and compute the error against a second, unquantized copy of the scaled input. The reconstruction may stay clipped to the normal range; that is what the model should output anyway.
  - Status: fixed; int8 verdicts match float on all 218 test windows (S58).
- **P30. With one autoencoder, the threshold depends on the training seed.** Found in S58.
  - Symptom: trained on the same eight recordings, seeds 0–3 gave thresholds of 0.89, 0.50, 0.59 and 0.77, and caught 9, 15, 15 and 7 of 15 blocked windows; the blocked scores themselves stayed at 0.54–1.2.
  - Cause: the threshold is 3× the single highest held-out score, so one model that happens to reconstruct one recording badly moves it a lot.
  - Fix: average the scores of five models trained from different seeds. Four groups of five seeds gave thresholds of 0.435–0.474, each catching 15/15 blocked and flagging 0/56 restart windows. No fault data was used to choose this.
  - Status: fixed; the board runs the five-model average as one ONNX graph.
- **P31. The ONNX Runtime build ran the PC out of memory.** Found in S59.
  - Symptom: the host froze and had to be hard rebooted; the kernel's out-of-memory killer had killed the desktop app. Seven build tasks were left half done.
  - Cause: the build ran 8 tasks at once, each compiling with 8 jobs. protobuf, boost, numpy and the other C++ packages ONNX Runtime pulls in each use far more memory per compile job than the earlier image did, and the host has 14 GB and no swap.
  - Fix: cleaned the seven half-done recipes and rebuilt with 4 tasks × 4 jobs (`BB_NUMBER_THREADS=4`, `PARALLEL_MAKE="-j 4"`) and the build container capped at 10 GB, so running out of memory fails the build instead of freezing the host.
  - Status: fixed (S59).
- **P32. The ONNX Runtime build filled the disk.** Found in S59.
  - Symptom: ONNX Runtime compiled, then packaging failed with "No space left on device"; the build disk was full.
  - Cause: TI's recipe builds and installs the unit-test programs whatever its settings say, and they are large: the recipe's work directory reached 17 GB.
  - Fix: `meta-vibmon` carries a copy of the recipe with the unit tests and Python bindings taken out (CMake told to build neither), and TI's copy is masked in `kas.yml`. The patches are copied unchanged.
  - Status: fixed (S59).
- **P33. Live, settled normal running gets short false alarms.** Found in S62.
  - Symptom: in each 6 min run, two flagged windows within 10 s of each other with the fan settled: 1.8 and 2.1 at 120–125 s (laptop on the table), 0.85 and 1.78 at 295 s and 305 s (laptop off the table). Every other settled window scored at most 0.44.
  - Cause: not known. In both S62 cases the rotation peak dropped at the same time (8.4e-3 to 7.6e-3 in run 1; 8.2e-3 to 6.2e-3 in run 2), but in S66 it dropped in 12 windows that scored normally, so that is not the cause on its own. With the bands printed (S66), one flagged pair is a 5–55 Hz burst like the table bursts of P27, and one window a 1–2 dB rise between 256 and 809 Hz.
  - Effect: 4 of 171 settled windows flagged over S62–S64 (an earlier count here said 135), 3 of 720 in the 60 min of S66 (0.42%), 1 of 104 on another day (S68: a 2–3 dB rise in three bands above 457 Hz, one window); never 3 in a row, so 0 ALARMs. The faults flag every window (S58, S61, S65).
  - Fix: `vibmon` raises ALARM only after 3 FAULT windows in a row (S64), which none of these reach; each window's verdict is still printed, so per-window false-alarm rates can still be reported. `-v` prints the bands, to check the next one against the rotation peak.
  - Status: worked around (S64); cause still not known. Whether anything was disturbed in S62 is not known.

## 2026-12-23

### Steps

- **S68.** The short test session on another day (planned in Next on 2026-12-22), the day after the S57 training data and S62–S66. Fan off since the evening before, laptop off the fan's table, mount unchanged since S47 (the user confirmed). Board booted from SD (U-Boot 2025.01), logged in, PC time 09:16. Each run with `tools/serial_run.py`; outputs `data/live/s68-*.txt`.
  1. Cold start, `vibmon -v -n 72`: 4 "fan off" windows, the user switched the fan on from a distance, the rotation line appeared in the 25 s window at 41.1 Hz, then 36 windows "waiting" while it climbed to 50.6 Hz (from 105 s). Spin-up scores up to 6.3 in the first 35 s of rotation, below the threshold from 60 s (0.64, then 0.07–0.30). After the hold, **32/32 normal** (0.06–0.28, median 0.14).
  2. Normal, 5 min, `vibmon -v -w 0 -n 60`: **1 of 60 windows flagged** (30 s, score 1.29), the rest 0.05–0.21; 0 ALARMs. Against each band's median over the run, that window had 457–507 Hz up 2.7 dB, 558–608 Hz up 1.6 dB and 759–809 Hz up 3.1 dB, nothing below 457 Hz up more than 0.6 dB; the rotation peak was 7.4e-3 against a median of 7.9e-3. Like the 1655 s window of S66 (a 1–2 dB rise above 256 Hz, one window). Nothing was touched (P33).
  3. Blocked intake, card taped over part of the intake as in S50, started about 20 s after the user's go; then the rub (zip tie in the guard gap to the stop, as S55); then normal again with both removed:

    | State | Model FAULT | ALARM from | Scores | Baseline FAULT | Rotation |
    |---|---|---|---|---|---|
    | Blocked intake | 12/12 | 15 s | 1.05–1.98 | 0/12 | 50.6 Hz |
    | Blade rub | 12/12 | 15 s | 70–135 | 0/12 | 50.6–52.1 Hz |
    | Normal after | 0/12 | none | 0.12–0.31 | 0/12 | 50.6 Hz |

  - Against S65 (same steps, the day before): the blocked intake scored about twice as high (lowest window 2.25× the threshold, against 1.06×), the card being taped on by hand each time; the rub scored higher too (P28). Normal-after scores are about the same (0.11–0.26 in S65). The thin blocked margin of S65 did not get thinner on another day.
  - Settled normal windows today: 1 of 104 flagged (cold start 32, normal 60, normal after 12), 0 ALARMs. With S62–S66: 8 of 1,007 (0.8%).
  - Baseline: 0 flagged in every run, faults included, as in S65.
  - 0 FIFO overflows in every run; features 6.4 ms, model 1.4–1.5 ms per window; CPU 1.3 s per 60 s (2% of one core); 28–29 MB maximum resident, all as in S65 and S66.

### Problems

- P33 seen once more (S68, one window); updated in place under 2026-12-22.

### Next

The goal (README) is an autoencoder trained only on normal data, run on the board with ONNX Runtime and compared with the rotation-peak threshold. `detect.py`'s 300–420 Hz threshold is a reference only, so it is not ported to the board on its own; the board gets one C program built around the model.

- Keep the laptop, and anything else, off the fan's table for all further recordings (P27, S57).
- Switch-ons (P25), decided 2026-12-22: the board program holds verdicts after a switch-on, from when the rotation line appears until about 3 min later (cold spin-up settles in 2–3 min, S48, S52), and reports that it is waiting. The model is unchanged. Giving the model the speed instead stays a possible later improvement.
- Second fault recorded (S55, S56). Possible extra: a lighter rub, the tie pulled partly back (P28).
- The board program catches both faults live and stays quiet on normal running (S61–S65), on another day as well (S68). The FIFO sample-loss and jitter numbers are in S39. The false-alarm rate over 60 min is in S66. The README has the results (S67), updated with S68.
- Left out on purpose (2026-12-22): a light and a heavy block, and a lighter rub (P28).
- Fold `ae_check.py` into `train.py` or retire it; `train.py` now holds the model and the evaluation.
- Deferred: a faster SPI clock (now 1 MHz for the jumper wires; the BMI160 allows 10 MHz) to cut the FIFO's CPU cost (S39). It doesn't affect data quality or loss. Revisit if on-board inference turns out short of CPU, or once the sensor has a soldered connection; check samples with `tools/stream.sh` at each step up.
- Open low-priority items: P17, P21.
