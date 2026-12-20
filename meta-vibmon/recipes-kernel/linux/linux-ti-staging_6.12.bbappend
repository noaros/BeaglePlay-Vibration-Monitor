FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += "file://bmi160.cfg"

# TI's setup-defconfig.inc merges these into the defconfig.
KERNEL_CONFIG_FRAGMENTS:append = " ${WORKDIR}/bmi160.cfg"
