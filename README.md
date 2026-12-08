# BeaglePlay-Vibration-Monitor

**Goal (planned, no code yet):** an edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay). An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and CPU and memory use, compared against a simple threshold on the vibration peak at the fan's rotation frequency.

## Log

Iterations in order, oldest first. Each names the spec step it belongs to.

### 1. Pin the Yocto layers (step 1: image)

Started Dec 8, 2026 · in progress

Plan: a `kas.yml` pinning poky, meta-openembedded, meta-arm, meta-ti and meta-arago to commits on the scarthgap branch, with the BeaglePlay machine name checked in meta-ti. It builds a plain `core-image-minimal` for now.

Done when: `kas checkout` fetches the layers and `kas build kas.yml` is the only command needed to build the first image.

Result: (filled in when done)
