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
- **P5. Cannot log in: root is locked.** Found in S8; fixed in S9, checked on the card in S10.
  - Symptom: at the serial login prompt, `root` gives `Login incorrect` at once, without asking for a password.
  - Cause: since scarthgap, an image only allows a password-less root login when the image feature `empty-root-password` is set (the older `debug-tweaks` bundled it). `kas.yml` set no image features, so the root account was locked.
  - Fix: add `empty-root-password` and `allow-root-login` to `EXTRA_IMAGE_FEATURES` in `kas.yml`. This is acceptable only because the board is a lab device reached over its serial console, and the image has no SSH server or other network login. No password is set or stored in the repo.
  - Status: fixed in the build; to be confirmed by logging in on the board.
- **P6. `hwclock` errors at boot, clock at 2018.** Found in S8.
  - Symptom: three `hwclock: can't open '/dev/misc/rtc'` lines, and the date shows `Fri Mar 9 12:34:56 UTC 2018`.
  - Cause: not yet checked; likely no RTC device node in this image or kernel config, and the board has no network time without Ethernet. Probably harmless for now.
  - Status: open, low priority (timestamps matter later for timing measurements, which will use the monotonic clock anyway).
- **P7. No network at boot.** Found in S8.
  - Symptom: `udhcpc` gets no lease on `eth0`, then `ip: SIOCGIFFLAGS: No such device` for a second interface.
  - Cause: no Ethernet cable connected (expected). The second message is the default network config naming an interface this board doesn't have under that name; not checked yet.
  - Status: open, low priority; the board is reached over serial.
- **P8. Harmless boot messages noted.** Found in S8.
  - U-Boot: `Failed to load 'uEnv.txt'`, `Cannot persist EFI variables without system partition`, a random MAC for the second Ethernet port; GRUB: `serial port 'com0' isn't found` (GRUB's own console only, the kernel console works).
  - Status: none stopped the boot; no action.
- **P9. Tooling slip on the host.** Found in S8; fixed in S8.
  - Symptom: stopping the serial capture with `pkill -f <script name>` also killed the shell that ran it, so the next command in it never ran.
  - Cause: that shell's own command line contained the same name, so `pkill -f` matched it too.
  - Fix: stop background jobs by PID or job ID instead.
  - Status: resolved.

### Next

- Boot the reflashed card and log in on the serial console (confirms P5).
