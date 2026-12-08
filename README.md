# BeaglePlay-Vibration-Monitor

**Goal (in progress):** an edge AI vibration monitor on a BeaglePlay (TI AM625) running a custom Yocto Linux image. A BMI160 accelerometer is read through my own Linux kernel driver (IIO framework, device-tree overlay). An int8 autoencoder, trained only on normal vibration data, runs on the Cortex-A53 cores with ONNX Runtime and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and CPU and memory use, compared against a simple threshold on the vibration peak at the fan's rotation frequency.

## Build

Needs kas 4 or later (tested with 5.5; `pip install kas`) and a Linux host with 100+ GB free. From the repo root:

```
kas build kas.yml
```

Downloads and the build cache go in `yocto-cache/` next to the repo checkout, not inside it.

## Log

Iterations in order, oldest first. Each is a small piece of the goal above.

### 1. Pin the Yocto layers

Started and done Dec 8, 2026

Plan: a `kas.yml` pinning poky, meta-openembedded, meta-arm, meta-ti and meta-arago to scarthgap commits, building a plain `core-image-minimal` for now.

Machine: `beagleplay-ti` (TI's kernel, the one in TI's Processor SDK) rather than `beagleplay` (BeagleBoard.org's kernel and U-Boot), because this project uses none of the BeagleBoard extras. It may also leave the mikroBUS SPI pins free; to be confirmed. If the first boot fails, switching to `beagleplay` is a one-line change.

Done when: `kas checkout` fetches every layer at its pinned commit, and every layer is compatible with scarthgap with its dependencies present. Proving the build moved to iteration 2.

Result: all five repos checked out at their pinned commits, and every layer passed both checks. BitBake has not run yet.
