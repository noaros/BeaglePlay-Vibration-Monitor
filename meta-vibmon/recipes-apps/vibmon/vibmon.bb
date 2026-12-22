SUMMARY = "Fan vibration monitor: autoencoder on the BMI160 FIFO stream"
DESCRIPTION = "Reads the BMI160 at 1600 Hz from its hardware FIFO, computes \
the model's input (16 log10 band medians of the Welch PSD), runs the int8 \
autoencoder with ONNX Runtime's C API and prints a verdict every 5 s, next \
to the rotation-peak baseline. Also installs three recordings to check it \
against the PC (vibmon -f)."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

# The program, the model and the test recordings live in the repo, outside
# the layer, so there is one copy of each.
FILESEXTRAPATHS:prepend := "${THISDIR}/../../../src:${THISDIR}/../../../model:${THISDIR}/../../../data/rec:"
SRC_URI = " \
    file://vibmon.c \
    file://ae_int8.onnx \
    file://ae.json \
    file://s2-rub-normal-1.bin \
    file://s2-eve-blocked-1.bin \
    file://s2-rub-1.bin \
"
S = "${WORKDIR}"

DEPENDS = "onnxruntime"

do_configure[noexec] = "1"

do_compile() {
    ${CC} ${CFLAGS} ${LDFLAGS} -Wall -Wextra -o vibmon vibmon.c \
        -lonnxruntime -lm
}

do_install() {
    install -d ${D}${bindir} ${D}${datadir}/vibmon/test
    install -m 0755 vibmon ${D}${bindir}/vibmon
    install -m 0644 ae_int8.onnx ae.json ${D}${datadir}/vibmon/
    install -m 0644 s2-rub-normal-1.bin s2-eve-blocked-1.bin s2-rub-1.bin \
        ${D}${datadir}/vibmon/test/
}
