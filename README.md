# Zephyr-Vibration-Monitor

**Goal (in progress, not yet built):** an edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay). An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and CPU and memory use, compared against a simple vibration-level threshold.

The project began as a Zephyr build for an STM32L5 and moved to embedded Linux before any code was written; the repository name is left over from that plan.
