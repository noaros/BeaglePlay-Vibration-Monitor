# ONNX Runtime 1.20.1 wants abseil 20240722. meta-arago-extras upgrades abseil-cpp to it,
# but only for TI's "arago" distro; this image uses poky, so apply the same upgrade here.
require recipes-devtools/abseil-cpp/abseil-cpp-arago.inc
