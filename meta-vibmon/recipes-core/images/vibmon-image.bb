SUMMARY = "Minimal image for the BeaglePlay vibration monitor"
LICENSE = "MIT"

require recipes-core/images/core-image-minimal.bb

# Only the kernel modules this project needs, not the whole set.
IMAGE_INSTALL += " \
    kernel-module-bmi160-spi \
    kernel-module-spi-omap2-mcspi \
    kernel-module-rtc-bq32k \
    kernel-module-rtc-ti-k3 \
"
