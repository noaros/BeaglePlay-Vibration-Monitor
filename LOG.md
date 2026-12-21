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
- **S45.** First fan recordings, 30 s each, all with 0 overflows and matching md5 (in `data/rec/`, with a `.txt` each):
  - `fan-off`: fan still, the reference.
  - `fan-on`: started right after switching the fan on. The fan was still speeding up: rotation rose steadily from 41.5 to 45.4 Hz over the 30 s, which smears every order (blade-pass swept about 456–499 Hz). Kept, but not usable as the normal state.
  - `fan-on-2`: about 3 minutes after switch-on, at steady speed. RMS 0.13 / 0.24 / 0.35 m/s² on X / Y / Z (fan off: about 0.04).
  - For later recordings: wait a few minutes after switching the fan on before recording.
- **S46.** Spectrum of `fan-on-2` against `fan-off`, with the new `tools/spectrum.py` (Welch, 16,384-point Hann, 75% overlap, at the measured 1617.8 Hz; prints the rotation per 2 s and every order of it; plots with `--png`). Plot: [spectrum, fan on](docs/images/spectrum-fan-on.png).
  - Rotation: 49.9 Hz (2,993 rpm), steady to the 0.13 Hz resolution of the 2 s windows. It is by far the strongest line (about 130,000× the fan-off level), 65% on Z, which is normal to the breadboard and so along the fan's axis (the once-per-turn force from imbalance would be expected mostly radial, on X and Y; the rocking of the clamped frame may explain Z, not checked).
  - Not mains: the fan runs on DC from its USB charger, and the spin-up in `fan-on` sweeps through 41–45 Hz, so the line follows the fan.
  - Blade-pass (11×): 548.9 Hz, about 100× the fan-off level, 78% on Y. Clear, but weaker than most lower orders.
  - Every order 1×–16× is present; 3× (149.7 Hz, mostly Z) is the second strongest.
  - Three more lines at about 520, 620 and 770 Hz are orders above Nyquist folded back (→ P24).

- **S47.** First fault recording: `blocked-partial`, 30 s, 0 overflows, md5 matching. The intake face partly covered with taped plastic (not the full card planned in S43); recorded about 20 s after the cover went on, fan running throughout. Plot: [spectrum, partly blocked](docs/images/spectrum-blocked-partial.png). Compared with `fan-on-2`, order by order at each recording's own speed:
  - Speed rose 3.3%, from 49.9 to 51.5 Hz (3,091 rpm), steady over the 30 s. Expected for an axial fan: less air moved means less load on the motor.
  - 2× rotation rose about 30× in power (mostly X), 3× about 3.7×, 5× and 6× about 4–6×. 1× fell slightly (0.72×), and blade-pass (11×) fell to 0.6×.
  - The broadband hump at about 300–420 Hz in `fan-on-2` is gone (floor in 300–520 Hz down about 20%); likely airflow noise, which drops with less flow (not checked).
  - RMS 0.19 / 0.20 / 0.30 m/s² on X / Y / Z, against 0.13 / 0.24 / 0.35 normal: total about the same, so the overall level alone would not show this fault.
  - Caveat: one recording of each state, and taping the cover on touched the fan in its clamp, which can itself change the low orders (2× and 3× especially). The speed rise is the change least likely to come from handling. Repeat recordings are needed before reading much into the order changes.

- **S48.** Recorded normal again, `fan-on-3`, 30 s, 0 overflows, md5 matching: cover removed, intake open. The clamp had been reseated while trying out the cover, so this is normal after a change of mounting, which is what it tests. Compared with `fan-on-2` (normal before) and `blocked-partial` (S47):
  - Speed: 50.5 Hz, wandering 50.3–50.6 within the 30 s, against 49.9 Hz steady in `fan-on-2`. So normal speed itself varies by about 1%; the blocked 51.5 Hz is still above both, by 2% over `fan-on-3`.
  - Orders vary a lot between the two normal recordings: 2× is 8× stronger after the reseat, 6× and 10× about 3.5×, blade-pass 0.46×. Most of the blocked/normal ratios from S47 (1.5–4×) are inside this normal-to-normal spread, so they don't show the fault on their own. 2× is the most mounting-sensitive.
  - Broadband floor at 300–420 Hz: 90 and 108 normal, 57 blocked. Consistent so far, with only one blocked recording.
  - RMS 0.18 / 0.28 / 0.41 m/s² on X / Y / Z, higher than `fan-on-2`: also moves with mounting.
  - So far: the speed and the 300–420 Hz broadband level separate partly blocked from normal; the order amplitudes mostly track how the fan sits in its clamp. A mount that stays the same (no reseating between recordings) matters as much as the fault itself.

- **S49.** Started a new series of fan recordings, normal → partly blocked → normal, using `fan-on-3` (S48) as its first normal. Each recording 30 s, about 20 s after the change, 0 overflows, md5 matching:
  - `blocked-2`: intake partly covered with taped plastic again.
  - `fan-on-4`: cover removed. Taking the cover off shifted the clamp a little.
  - All five steady recordings so far (rotation is the median of 2 s windows, its range in brackets; noise level is the median spectrum level in the band, x+y+z):

    | Recording | State | Rotation (Hz) | Noise 300–420 Hz | 1× power | 2× power |
    |---|---|---|---|---|---|
    | `fan-on-2` | normal | 49.88 (49.88–50.01) | 90 | 4.0e6 | 2.6e4 |
    | `blocked-partial` | partly blocked | 51.51 (51.51) | 57 | 2.9e6 | 7.9e5 |
    | `fan-on-3` | normal | 50.51 (50.26–50.63) | 108 | 5.2e6 | 2.1e5 |
    | `blocked-2` | partly blocked | 52.38 (52.26–52.38) | 93 | 3.3e6 | 6.3e3 |
    | `fan-on-4` | normal | 50.38 (50.26–50.51) | 77 | 2.8e5 | 2.3e5 |

  - Speed is the one feature that holds: normal stayed within 49.9–50.6 Hz over about 45 minutes, partly blocked was 51.5 and 52.4 Hz (how much it rises likely depends on how much of the intake is covered). The gap between the fastest normal and slowest blocked window is about 0.9 Hz, 1.7%.
  - The 300–420 Hz noise level does not hold up: `blocked-2` (93) is inside the normal range (77–108).
  - Order amplitudes follow the mounting, not the fault: 1× fell 18× between `fan-on-3` and `fan-on-4` with only the clamp shifting; 2× swung over 100× across recordings in no pattern with the state. RMS likewise.
  - So with this mount, a fault detector can rely on rotation speed only. Speed alone cannot tell a blocked intake from other things that change speed (supply voltage, temperature, wear), and that is not tested.

- **S50.** Series 2, the redone fan recordings with the reworked setup: `s2-blocked-1` (intake partly blocked, no blade contact), then `s2-normal-1` (block removed, clamp not changed). 30 s each, about 20 s after the change, 0 overflows, md5 matching. Plot: [spectrum, series 2 blocked against normal](docs/images/spectrum-s2-blocked-1.png).
  - The mount held: 1× power 2.7e5 normal against 2.6e5 blocked, RMS close (0.11 / 0.09 / 0.15 against 0.12 / 0.11 / 0.17 m/s²). In S49, one clamp shift changed 1× by 18×.
  - Speed went down, not up: 50.2 Hz normal (50.0–50.3), 49.9 Hz blocked (49.5–50.0). Both partial blocks in S47/S49 raised it by 2–4%. So the direction depends on how the intake is blocked; speed alone is not a reliable blocked-intake feature after all.
  - New in the blocked recording: a peak at 28.3 Hz (about 0.56× rotation, not an order), 11× above the normal background there and 96% on Y; none of the seven other fan-on recordings has it. Also a broad hump at 105–130 Hz, about 4× the normal level. A peak at a fixed fraction of rotation that is not an order is what rotating stall looks like (stall cells in a throttled axial fan travel slower than the rotor); likely the cause, not confirmed.
  - Noise at 300–420 Hz: 63 blocked against 104 normal, as in `blocked-partial` (57) but not `blocked-2` (93). Blade-pass (11×) about 3× higher blocked.
  - One pair so far; repeats are needed to see whether the 28 Hz peak and the 105–130 Hz hump come back each time the block goes on.

- **S51.** Repeated the series 2 pair: `s2-blocked-2`, then `s2-normal-2`; clamp not changed, no blade contact, 30 s each, 0 overflows, md5 matching. All four series 2 recordings (noise levels are medians of the spectrum in the band, x+y+z; plot of the noise levels with the peaks smoothed out: [series 2 noise](docs/images/noise-s2.png)):

    | Recording | Rotation (Hz) | Peak 20–40 Hz | Hump 105–130 Hz | Noise 300–420 Hz | Blade-pass (11×) |
    |---|---|---|---|---|---|
    | `s2-normal-1` | 50.20 | none (102) | 50 | 104 | 820 |
    | `s2-blocked-1` | 49.88 | 28.3 Hz, 1135 | 220 | 63 | 2,800 |
    | `s2-normal-2` | 50.38 | none (96) | 50 | 106 | 870 |
    | `s2-blocked-2` | 50.51 | none (101) | 59 | 64 | 1,300 |

  - The 28 Hz peak and the 105–130 Hz hump of S50 did not come back, so they are not a reliable sign of the block; something in that one recording (where exactly the block sat, or a stall that comes and goes) made them.
  - Speed again goes either way (down in pair 1, up 0.13 Hz in pair 2): not a feature.
  - What held in both pairs: the broadband noise at 300–420 Hz drops by about 40% with the block (63, 64 against 104, 106), and blade-pass rises 1.5–3.4×. The noise drop matches `blocked-partial` (S47) too; in series 1 `blocked-2` did not show it, but there the mount was shifting.
  - The likely reading: the 300–420 Hz noise is airflow noise from the blades, and less air through the fan means less of it.
  - Order amplitudes still drift a little with the mount steady (2× from 4.2e4 to 1.7e5 between the two normal recordings), less than in series 1.

- **S52.** Third series 2 pair: `s2-blocked-3`, then `s2-normal-3`; same conditions as S51, 0 overflows, md5 matching. All six series 2 recordings, with the 300–420 Hz noise level also taken over each 5 s window (2,048-point spectra), since a detector would decide on short windows:

    | Recording | Rotation (Hz) | Noise 300–420 Hz, 30 s | Noise per 5 s window | Blade-pass (11×) | 2× |
    |---|---|---|---|---|---|
    | `s2-normal-1` | 50.20 | 104 | 93–111 | 820 | 4.2e4 |
    | `s2-normal-2` | 50.38 | 106 | 97–114 | 870 | 1.7e5 |
    | `s2-normal-3` | 50.63 | 108 | 99–117 | 960 | 3.3e5 |
    | `s2-blocked-1` | 49.88 | 63 | 58–66 | 2,800 | 2.4e4 |
    | `s2-blocked-2` | 50.51 | 64 | 62–66 | 1,300 | 3.3e5 |
    | `s2-blocked-3` | 50.38 | 65 | 62–69 | 3,300 | 1.1e6 |

  - The 300–420 Hz noise level separates the states in all three pairs, and in every 5 s window: normal 93–117, blocked 58–69, a gap of about 25 between the closest windows. A threshold near 80 would sort all 36 windows correctly.
  - Blade-pass also separates them (normal 820–960, blocked 1,300–3,300), with a smaller margin and more spread on the blocked side.
  - Speed and 2× do not: both overlap between the states.
  - These are all from one session, one block and one mount, so the threshold is not yet tested against other days, temperatures or a different amount of blocking.
  - The room's HVAC was running during this pair (`s2-blocked-3` and `s2-normal-3`), and not during the earlier ones. Checked for its effect: no new lines that aren't fan orders, and the noise levels in every band from 1 to 809 Hz match the earlier recordings of the same state (1–40 Hz, where a blower or building vibration would show, unchanged). The one difference: in `s2-normal-3` the fan speed wandered over 50.26–50.76 Hz in 2 s steps, against 0.1–0.25 Hz in the other series 2 recordings, which smears the orders a little. A draft from the vents changing the fan's load would do that; not confirmed. The 300–420 Hz noise level was unaffected (108, inside the normal range).

### Problems

- **P24. Orders above Nyquist fold back into the spectrum.** Found in S46.
  - Symptom: lines at about 520, 620 and 770 Hz that are not multiples of the 49.9 Hz rotation.
  - Cause: aliasing. The sensor samples at 1617.8 Hz, so Nyquist is 809 Hz, and its accel filter in normal mode does not cut everything above that. 17× (848 Hz) folds to 770 Hz, 20× (998 Hz) to 620 Hz, and 22× (1,097 Hz, twice blade-pass) to 520 Hz.
  - Effect: a fault that shows above 809 Hz (twice blade-pass and up) still appears, but at a folded frequency, and can land near a real order. Rotation and blade-pass themselves are below Nyquist.
  - Status: open, known. Options if it matters: the BMI160's highest accel rate is 1600 Hz, so no faster sampling; label folded lines when reading spectra, or check whether its filter setting (`acc_bwp`) can cut more.

### Next

- Try a simple detector: the 300–420 Hz noise level per 5 s window, threshold about 80 (S52), first on the PC against all recordings, then on the board. Blade-pass as a second feature.
- Test it on recordings from another day, and with a different amount of blocking. The recordings S45–S49 are setup trials.
- Later fault states: light blade rub (a flexible strip on its own stand flicking the blade tips), kept separate from the blocked intake.
- Deferred: a faster SPI clock (now 1 MHz for the jumper wires; the BMI160 allows 10 MHz) to cut the FIFO's CPU cost (S39). It doesn't affect data quality or loss. Revisit if on-board inference turns out short of CPU, or once the sensor has a soldered connection; check samples with `tools/stream.sh` at each step up.
- Open low-priority items: P17, P21.
