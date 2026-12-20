FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

SRC_URI += " \
    file://bmi160.cfg \
    file://0001-arm64-dts-ti-k3-am625-beagleplay-add-BMI160-mikroBUS.patch \
    file://0002-iio-imu-bmi160-add-hardware-FIFO-support.patch \
"

# TI's setup-defconfig.inc merges these into the defconfig.
KERNEL_CONFIG_FRAGMENTS:append = " ${WORKDIR}/bmi160.cfg"

# Only the device trees this board needs: the BeaglePlay DTB and the BMI160
# overlay (added by the patch above). Clearing KERNEL_DEVICETREE_PREFIX stops
# meta-ti from inheriting ti-devicetree-prefix, which would otherwise replace
# this list (it is applied after bbappends) with every DTB in the kernel source
# matching the prefixes, SK boards and camera overlays included.
KERNEL_DEVICETREE_PREFIX = ""
KERNEL_DEVICETREE = " \
    ti/k3-am625-beagleplay.dtb \
    ti/k3-am625-beagleplay-bmi160.dtbo \
"
