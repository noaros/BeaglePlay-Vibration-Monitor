SUMMARY = "U-Boot uEnv.txt that boots the kernel with the BMI160 overlay"
DESCRIPTION = "U-Boot's envboot loads uEnv.txt from the boot partition before \
its standard boot scan. This one runs TI's bootcmd_ti_mmc, which loads the \
kernel and the board DTB from /boot in the root file system and applies each \
overlay in name_overlays. If anything in it fails, U-Boot falls back to the \
EFI/GRUB boot, without the overlay."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://uEnv.txt"
S = "${WORKDIR}"

inherit deploy nopackages

do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_deploy() {
    install -m 0644 ${S}/uEnv.txt ${DEPLOYDIR}/uEnv.txt
}
addtask deploy after do_install before do_build

COMPATIBLE_MACHINE = "beagleplay-ti"
PACKAGE_ARCH = "${MACHINE_ARCH}"
