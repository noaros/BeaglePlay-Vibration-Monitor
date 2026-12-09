# BeaglePlay-Vibration-Monitor

**Goal (in progress):** an edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay). An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and CPU and memory use, compared against a simple threshold on the vibration peak at the fan's rotation frequency.

## Results

None yet.

## Log

Iterations in order, oldest first. Each is a small piece of the goal above.

### 1. Pin the Yocto layers

Started and done Dec 8, 2026

Plan: a `kas.yml` pinning poky, meta-openembedded, meta-arm, meta-ti and meta-arago to scarthgap commits, building a plain `core-image-minimal` for now.

Machine: `beagleplay-ti` (TI's kernel, the one in TI's Processor SDK) rather than `beagleplay` (BeagleBoard.org's kernel and U-Boot), because this project uses none of the BeagleBoard extras. It may also leave the mikroBUS SPI pins free; to be confirmed. If the first boot fails, switching to `beagleplay` is a one-line change.

Done when: `kas checkout` fetches every layer at its pinned commit, and every layer is compatible with scarthgap with its dependencies present. Proving the build moved to iteration 2.

Result: all five repos checked out at their pinned commits, and every layer passed both checks. BitBake has not run yet.

### 2. Build the image

Started Dec 8, done Dec 9, 2026

Plan: run `kas build kas.yml` on the build host and fix whatever stops it. Fixes go in `kas.yml` or on the build host (its packages, or a workaround noted under Result): no new layers, recipes or image contents yet, so the target stays `core-image-minimal`. Note the build time, the disk used by `yocto-cache/` and `build/`, and any warnings.

Done when: the build finishes with no errors and `build/deploy-ti/images/beagleplay-ti/` holds `core-image-minimal-beagleplay-ti.rootfs.wic.xz` (meta-ti's K3 machines also make `.wic.bmap` and `.tar.xz`). Booting it on the board is left for a later iteration. (Path corrected after the build: the plan said `build/tmp/deploy/images/`.)

Result: built with no errors. All 6817 tasks succeeded and the image is in `build/deploy-ti/images/beagleplay-ti/`: meta-ti puts all its output in `deploy-ti/` (`TI_COMMON_DEPLOY`). It holds `core-image-minimal-beagleplay-ti.rootfs.wic.xz` (31 MB), its `.wic.bmap` and `.tar.xz`, and the boot files (`tiboot3.bin`, `tispl.bin`, `u-boot.img`). The kernel is TI's 6.12.57 (`linux-ti-staging`), with U-Boot 2025.01.

- Build host: a cloud Linux container (Ubuntu 24.04, 4 cores, 15 GB RAM, about 60 GB free disk). All its traffic goes through a local HTTPS proxy. BitBake will not run as root, and every HTTPS fetch by the separate build user failed. The cause was not pinned down: a later test showed the proxy accepts non-root users, so most likely the build user lacked the proxy setting (`HTTPS_PROXY`) or a CA bundle that trusts the proxy. Most sources came from the Yocto source mirror instead. The kernel's git history (5.3 GB) came too slowly that way, so I cloned it as root into `yocto-cache/downloads/git2/`. A normal build host needs none of this.
- Fix in `kas.yml`: `INHERIT += "rm_work"`, so each recipe's work folder is deleted once built. Added to keep `build/` within the disk. Since then the kernel is excluded (`RM_WORK_EXCLUDE`), so kernel changes rebuild incrementally instead of from a fresh unpack.
- Time: 4 h 14 min from start to finish, but not a clean measure. The container was restarted once, and about an hour went on the slow kernel download. The run after the restart, which built only the kernel and the image (54 tasks), took 18 minutes.
- Disk at the end: `yocto-cache/` 15 GB (downloads 12 GB, shared state 4 GB), `build/` 14 GB.
- Warnings: 13 (each counted once across both runs), all of one kind ("Failed to fetch URL ..., attempting MIRRORS"), caused by the proxy above. None from building.

### 3. Boot it on the board

Planned Dec 9, 2026

Plan: write the iteration 2 image to a microSD card with `bmaptool`, then boot the BeaglePlay from the card, holding the USR button at power-on (without it, the board boots the Debian on its eMMC). Watch the boot on the 3-pin debug UART header (`ttyS2`, 115200 baud) through a 3.3 V USB-serial adapter. The image as built cannot be logged into: with no image features set, poky locks the root account (`root:*` in `/etc/passwd`). So first add `empty-root-password` and `allow-root-login` to `EXTRA_IMAGE_FEATURES` in `kas.yml` and rebuild. This is for development only and comes out before the image is used anywhere but on my desk. No other changes to the image.

Once logged in, note: the boot chain seen on the console (TI's R5 SPL, A53 SPL, U-Boot, GRUB, kernel), the time from power-on to the login prompt, `uname -a`, the model in `/proc/device-tree/model`, 4 CPUs in `/proc/cpuinfo`, total memory in `/proc/meminfo`, and that `/` is the card's second partition. Also check what the kernel does with the mikroBUS SPI (MCSPI2), left open in iteration 1: whether a device is bound to it, and to which driver, under `/sys/bus/spi/`.

Done when: the board boots from the card to a root shell on the serial console, running the 6.12.57 TI kernel built in iteration 2 (plus the login change), with no kernel panics or failed init scripts. Networking and anything past a shell are left for later iterations.

Result: not run yet.
