# Copy of meta-arago-extras' onnxruntime_1.20.1.bb (scarthgap, dd1b7f9) with the unit
# tests and Python bindings taken out. The original installs the test binaries in
# do_install:append whatever PACKAGECONFIG says, so tests can't be switched off there;
# built with them, the work directory reached 17 GB and filled the build disk.
# meta-arago's copy is masked in kas.yml. Patches copied unchanged.

DESCRIPTION = "ONNX Runtime is a cross-platform, high performance machine learning inferencing framework"
SUMMARY = "ONNX Runtime C/C++ shared library"
HOMEPAGE = "https://www.onnxruntime.ai/"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=0f7e3b1308cb5c00b372a6e78835732d"

SRC_URI = "\
	git://github.com/microsoft/onnxruntime.git;protocol=https;branch=rel-1.20.1 \
	git://github.com/HowardHinnant/date.git;protocol=https;branch=master;name=date;destsuffix=${S}/cmake/external/date \
	git://github.com/pytorch/cpuinfo.git;protocol=https;branch=main;name=cpuinfo;destsuffix=${S}/cmake/external/cpuinfo \
	git://github.com/google/flatbuffers.git;protocol=https;branch=master;name=flatbuffers;destsuffix=${S}/cmake/external/flatbuffers \
	git://github.com/dcleblanc/SafeInt.git;protocol=https;branch=master;name=safeint;destsuffix=${S}/cmake/external/safeint \
	git://gitlab.com/libeigen/eigen.git;protocol=https;branch=3.4;name=eigen;destsuffix=${S}/cmake/external/eigen \
	git://github.com/google/nsync.git;protocol=https;branch=master;name=nsync;destsuffix=${S}/cmake/external/nsync \
"
SRC_URI += "\
	file://0002-cmake-Fix-typo-in-option-text-s-buildings-bindings.patch \
	file://0003-ACL-Do-not-add-LD_LIBRARY_PATH-to-search-path-when-n.patch \
	file://0004-Do-not-include-CMAKE_CXX_FLAGS-in-build-information-.patch \
	file://0005-cmake-Print-out-result-of-find_package.patch \
	file://0001-Remove-executable-permission-bit-from-source-files.patch \
"

SRCREV_FORMAT = "default"
SRCREV = "5c1b7ccbff7e5141c1da7a9d963d660e5741c319"
SRCREV_date = "6e921e1b1d21e84a5c82416ba7ecd98e33a436d0"
SRCREV_cpuinfo = "ca678952a9a8eaa6de112d154e8e104b22f9ab3f"
SRCREV_flatbuffers = "0100f6a5779831fa7a651e4b67ef389a8752bd9b"
SRCREV_safeint = "4cafc9196c4da9c817992b20f5253ef967685bf8"
SRCREV_eigen = "e7248b26a1ed53fa030c5c459f7ea095dfd276ac"
SRCREV_nsync = "13de152c2a1cd73ff4df97bd2c406b6d15d34af3"

S = "${WORKDIR}/git"

# Only compatible with armv7a, armv7ve, and aarch64
COMPATIBLE_MACHINE = "(^$)"
COMPATIBLE_MACHINE:aarch64 = "(.*)"
COMPATIBLE_MACHINE:armv7a = "${@bb.utils.contains("TUNE_FEATURES","neon","(.*)","(^$)",d)}"
COMPATIBLE_MACHINE:armv7ve = "${@bb.utils.contains("TUNE_FEATURES","neon","(.*)","(^$)",d)}"

DEPENDS += "\
	onnx \
	abseil-cpp \
	protobuf \
	protobuf-native \
	boost \
	re2 \
	nlohmann-json \
	microsoft-gsl \
"

OECMAKE_SOURCEPATH = "${S}/cmake"

PACKAGECONFIG ??= "sharedlib"

PACKAGECONFIG[sharedlib] = "-Donnxruntime_BUILD_SHARED_LIB=ON, -Donnxruntime_BUILD_SHARED_LIB=OFF"

EXTRA_OECMAKE:append = " -Donnxruntime_BUILD_UNIT_TESTS=OFF -Donnxruntime_ENABLE_PYTHON=OFF"

PACKAGECONFIG[acl] = "-Donnxruntime_USE_ACL=ON, -Donnxruntime_USE_ACL=OFF, arm-compute-library"
PACKAGECONFIG[armnn] = "-Donnxruntime_USE_ARMNN=ON, -Donnxruntime_USE_ARMNN=OFF, armnn"
PACKAGECONFIG[armnn-relu] = "-Donnxruntime_ARMNN_RELU_USE_CPU=ON, -Donnxruntime_ARMNN_RELU_USE_CPU=OFF"
PACKAGECONFIG[armnn-bn] = "-Donnxruntime_ARMNN_BN_USE_CPU=ON, -Donnxruntime_ARMNN_BN_USE_CPU=OFF"

EXTRA_OECMAKE:append = " \
	-DFETCHCONTENT_FULLY_DISCONNECTED=ON \
	-DFETCHCONTENT_SOURCE_DIR_DATE=${S}/cmake/external/date \
	-DFETCHCONTENT_SOURCE_DIR_PYTORCH_CPUINFO=${S}/cmake/external/cpuinfo \
	-DFETCHCONTENT_SOURCE_DIR_PYTORCH_CLOG=${S}/cmake/external/cpuinfo \
	-DFETCHCONTENT_SOURCE_DIR_FLATBUFFERS=${S}/cmake/external/flatbuffers \
	-DFETCHCONTENT_SOURCE_DIR_SAFEINT=${S}/cmake/external/safeint \
	-DFETCHCONTENT_SOURCE_DIR_EIGEN=${S}/cmake/external/eigen \
	-DFETCHCONTENT_SOURCE_DIR_GOOGLE_NSYNC=${S}/cmake/external/nsync \
"

EXTRA_OECMAKE:append = " \
	-DONNX_CUSTOM_PROTOC_EXECUTABLE=${STAGING_BINDIR_NATIVE}/protoc \
	-Donnx_SOURCE_DIR=${RECIPE_SYSROOT}${PYTHON_SITEPACKAGES_DIR} \
	-DPython_INCLUDE_DIR=${STAGING_INCDIR}/${PYTHON_DIR}${PYTHON_ABI} \
	--compile-no-warning-as-error \
	--log-level=VERBOSE \
"

inherit python3-dir cmake

# package unversioned .so files in PN (they are not dev symlinks)
FILES_SOLIBSDEV = "${libdir}/libonnxruntime.so"
FILES:${PN} += "${libdir}/libonnxruntime_providers_shared.so"

INSANE_SKIP:${PN}-dbg += "libdir"
