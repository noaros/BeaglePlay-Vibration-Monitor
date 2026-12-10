# BeaglePlay-Vibration-Monitor

**Goal (in progress):** an edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay), written for this project instead of using the mainline `bmi160` driver. An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and CPU and memory use, compared against a simple threshold on the vibration peak at the fan's rotation frequency.

## Results

None yet.

## Log

Iterations in order, oldest first. Each is a small piece of the goal above.

### 1. Pin the Yocto layers

Started and done Dec 8, 2026

Plan: a `kas.yml` pinning poky, meta-openembedded, meta-arm, meta-ti and meta-arago to scarthgap commits, building a plain `core-image-minimal` for now.

Machine: `beagleplay-ti` (TI's kernel, the one in TI's Processor SDK) rather than `beagleplay` (BeagleBoard.org's kernel and U-Boot), because this project uses none of the BeagleBoard extras.

Done when: `kas checkout` fetches every layer at its pinned commit, and every layer is compatible with scarthgap with its dependencies present.

Result: all five repos checked out at their pinned commits, and every layer passed both checks.

### 2. Build the image

Started Dec 8, done Dec 9, 2026

Plan: run `kas build kas.yml` on the build host and fix whatever stops it. Fixes go in `kas.yml` or on the build host (its packages, or a workaround noted under Result): no new layers, recipes or image contents yet, so the target stays `core-image-minimal`. Note the build time, the disk used by `yocto-cache/` and `build/`, and any warnings.

Done when: the build finishes with no errors and `build/deploy-ti/images/beagleplay-ti/` holds `core-image-minimal-beagleplay-ti.rootfs.wic.xz` (meta-ti's K3 machines also make `.wic.bmap` and `.tar.xz`). (Path corrected after the build: the plan said `build/tmp/deploy/images/`.)

Result: built with no errors. All 6817 tasks succeeded and the image is in `build/deploy-ti/images/beagleplay-ti/`: meta-ti puts all its output in `deploy-ti/` (`TI_COMMON_DEPLOY`). It holds `core-image-minimal-beagleplay-ti.rootfs.wic.xz` (31 MB), its `.wic.bmap` and `.tar.xz`, and the boot files (`tiboot3.bin`, `tispl.bin`, `u-boot.img`). The kernel is TI's 6.12.57 (`linux-ti-staging`), with U-Boot 2025.01.

- Build host: a cloud Linux container (Ubuntu 24.04, 4 cores, 15 GB RAM, about 60 GB free disk). All its traffic goes through a local HTTPS proxy. BitBake will not run as root, and every HTTPS fetch by the separate build user failed. The cause was not pinned down: a later test showed the proxy accepts non-root users, so most likely the build user lacked the proxy setting (`HTTPS_PROXY`) or a CA bundle that trusts the proxy. Most sources came from the Yocto source mirror instead. The kernel's git history (5.3 GB) came too slowly that way, so I cloned it as root into `yocto-cache/downloads/git2/`. A normal build host needs none of this.
- Fix in `kas.yml`: `INHERIT += "rm_work"`, so each recipe's work folder is deleted once built. Added to keep `build/` within the disk. Since then the kernel is excluded (`RM_WORK_EXCLUDE`), so kernel changes rebuild incrementally instead of from a fresh unpack.
- Time: 4 h 14 min from start to finish, but not a clean measure. The container was restarted once, and about an hour went on the slow kernel download. The run after the restart, which built only the kernel and the image (54 tasks), took 18 minutes.
- Disk at the end: `yocto-cache/` 15 GB (downloads 12 GB, shared state 4 GB), `build/` 14 GB.
- Warnings: 13 (each counted once across both runs), all of one kind ("Failed to fetch URL ..., attempting MIRRORS"), caused by the proxy above. None from building.

### 3. Allow root login on the serial console

Started and done Dec 9, 2026

Plan: add `empty-root-password` to `EXTRA_IMAGE_FEATURES` in `kas.yml` and rebuild. The iteration 2 image cannot be logged into: with no image features set, poky locks the root account (`root:*` in `/etc/passwd`). This one feature should be enough for a login on the serial console. The image has no SSH server, so the SSH features (`allow-root-login`, `allow-empty-password`) are not needed.

Done when: the rebuild finishes with no errors, root's password field is empty in the new image's `/etc/passwd`, and the image manifest (its package list) is the same as in iteration 2.

Result: rebuilt with no errors or warnings in under 2 minutes. Of 6817 tasks, 15 ran (the rootfs and image steps) and the rest came from the shared-state cache. The new image's `/etc/passwd` has `root::0:0:...` (empty password field, was `root:*`), and its manifest is identical to iteration 2's, so the packages did not change. The new `core-image-minimal-beagleplay-ti.rootfs.wic.xz` is 31 MB, as before.

### 4. Boot it on the board

Started Dec 10, 2026

Plan: the driver, the device-tree overlay and the model in the goal all run on the BeaglePlay, and the image has only been built, never run there. Write the iteration 3 image to a microSD card with `bmaptool copy` (using its `.wic.bmap`) and boot the board from it, holding the USR button at power-on so it boots from the card, not the eMMC. Log in on the debug UART header with a 3.3 V USB-serial adapter at 115200 baud. No changes to `kas.yml` or the image. Note the time from power-on to the login prompt, and any errors or warnings in the boot log.

Done when: the board boots from the card to a login prompt on the serial console, root logs in with no password, `uname -r` shows TI's 6.12.57 kernel, and `nproc` shows 4 cores.
