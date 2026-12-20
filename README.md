# BeaglePlay Vibration Monitor

An edge AI fan fault detector on the BeaglePlay. A small int8 model runs on the board's Cortex-A53 cores under a custom Yocto Linux image and detects fan faults from vibration, read from a BMI160 accelerometer through the mainline Linux IIO driver.

## Goal

Detect two faults on a small 5 V fan, on the device, in real time:

- **Imbalance**: a small weight on one blade (raises the 1× rotation peak).
- **Blocked intake**: tape over part of the intake (changes the blade-pass peak).

The model is an autoencoder trained only on normal running, so a fault shows up as a high reconstruction error. It is compared against a simple threshold baseline, and the results (detection rate, false alarm rate, inference time) are measured on the board.

## How it works

- **Sensor**: BMI160 on a breakout, wired to the BeaglePlay's mikroBUS header over SPI, with INT1 on a GPIO for data-ready.
- **Kernel**: the mainline BMI160 IIO driver, with hardware FIFO support added (watermark interrupt instead of one interrupt per sample). Dropped samples and timing jitter at 1600 Hz are measured before and after. Carried as a patch to TI's 6.12 kernel.
- **Device tree**: an overlay that enables the mikroBUS SPI controller and describes the BMI160 on it.
- **Signal**: 1600 Hz sampling (frequencies up to 800 Hz), 1024-sample Hann windows (1.56 Hz bins).
- **Inference**: int8 model run with ONNX Runtime's C API on the A53 cores (the AM625 has no AI accelerator).
- **OS**: a minimal Yocto scarthgap (5.0 LTS) image for the `beagleplay-ti` machine, built with kas.

## Hardware

- BeaglePlay (TI AM625: 4× Cortex-A53, Cortex-M4F)
- BMI160 accelerometer breakout
- 6 cm 5 V USB fan, powered from a USB charger

## Status

Work in progress, built in small iterations.
