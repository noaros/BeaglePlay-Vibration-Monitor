# Project log

A record of the steps taken on this project, newest at the bottom, with problems called out in detail (symptom, cause, fix, status). Host-specific details (paths, user names, network details) are left out on purpose.

## 2026-12-20

### Steps

1. Started from an empty repo (README with the goal only). No files from the earlier attempt are reused; only the build host's shared Yocto download and sstate caches are, since BitBake re-checks everything in them by checksum.
2. Removed the earlier attempt's working tree from the build host to free disk space.
3. Wrote `kas.yml`: Yocto scarthgap (5.0 LTS), machine `beagleplay-ti` (TI's `linux-ti-staging` 6.12 kernel), image `core-image-minimal`. Only the layers needed to boot: poky (`meta`, `meta-poky`), meta-arm (`meta-arm`, `meta-arm-toolchain`, required by meta-ti-bsp) and meta-ti (`meta-ti-bsp`). Each is pinned to the scarthgap head of the day: poky `682da15a`, meta-arm `0a4b911d`, meta-ti `1b07747a`.
4. Enabled `rm_work` to keep the build folder small, and added a `.gitignore` for the build folder and layer checkouts.
5. Built in the kas 4.8 container (Debian 12 based; the host's own distro is not a tested scarthgap host), with 8 BitBake threads and `-j 8` (host has 14 GB RAM and no swap). 6817 tasks, all succeeded, no warnings or errors; 6329 came from the sstate cache, so it took 7.5 minutes. Build folder: 9.8 GB.
6. Output: `core-image-minimal-beagleplay-ti.rootfs.wic.xz` and its `.wic.bmap`, in `build/deploy-ti/images/beagleplay-ti/`.
7. Flashed the image to a 32 GB microSD card with `bmaptool copy` (91 MiB written, 3.5 s). The card now has a 128 MiB FAT boot partition (`tiboot3.bin`, `tispl.bin`, `u-boot.img`, kernel `Image`) and a 117 MiB ext4 root partition.

### Problems

1. **poky did not answer over `git://`.**
   - Symptom: `git ls-remote git://git.yoctoproject.org/poky` hung past 60 s; the same server answered at once over HTTPS.
   - Cause: probably the git protocol port (9418) is blocked or filtered on this network.
   - Fix: every layer URL in `kas.yml` uses `https://`.
   - Status: resolved.
2. **Not enough disk space to build.**
   - Symptom: 24 GB free on the build disk, less than a build needs (about 14 GB of build output plus caches).
   - Fix: removed the earlier attempt's tree (15 GB freed) and enabled `rm_work`.
   - Status: resolved for now (28 GB free after the build); watch it as layers are added.
3. **Images not where expected.**
   - Symptom: no `build/tmp/deploy/images/` folder after a successful build.
   - Cause: meta-ti builds the R5 boot loader as a second multiconfig (`tmp-k3r5`) and puts the shared output in `build/deploy-ti/images/beagleplay-ti/`.
   - Status: not a fault; the flash step uses that path.
4. **Host still showed the card's old partitions after flashing.**
   - Symptom: right after `bmaptool` finished, `lsblk` still listed the card's previous layout (boot, swap, rootfs).
   - Cause: the kernel had not re-read the partition table; the data on the card was already correct.
   - Fix: `blockdev --rereadpt` on the card, then checked with `fdisk -l` and by mounting the boot partition read-only.
   - Status: resolved; harmless, but easy to mistake for a failed flash.

### Next

- Boot the board from the card and watch the serial console.
