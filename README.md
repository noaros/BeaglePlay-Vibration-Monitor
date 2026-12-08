# BeaglePlay-Vibration-Monitor

**Status:** planned. No code yet.

An edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay). An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two faults in a small USB fan: an imbalanced blade and a blocked intake.

## Hardware

- BeaglePlay (TI AM625: 4× Cortex-A53). It has no AI accelerator, so inference runs on the A53 cores.
- BMI160 accelerometer breakout on the mikroBUS header over SPI, with its data-ready interrupt wired to a GPIO.
- 6 cm 5 V USB fan. Faults: a small weight on one blade (imbalance) and tape over part of the intake (blocked intake).

## Results to report

- Detection rate for each fault and false-alarm rate, on fresh live runs
- Inference time, CPU and memory use, and model size
- Float vs. int8 accuracy
- Whether the sensor buffer drops samples at 1600 Hz
- A baseline that flags when the vibration peak at the fan's rotation frequency passes a limit, measured on the same runs

## History

The project began as a Zephyr build for an STM32L5 and moved to embedded Linux before any code was written.
