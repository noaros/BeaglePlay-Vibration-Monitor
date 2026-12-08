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

Started Dec 8, 2026 · done Dec 8, 2026

Plan: a `kas.yml` pinning poky, meta-openembedded, meta-arm, meta-ti and meta-arago to commits on the scarthgap branch. It builds a plain `core-image-minimal` for now.

Decision (Dec 8): machine `beagleplay-ti` (meta-ti-bsp, TI's linux-ti-staging kernel) rather than `beagleplay` (meta-beagle, BeagleBoard.org's kernel and U-Boot). TI's kernel is the one TI ships for the AM62x in its Processor SDK, and this project uses none of the BeagleBoard-specific extras (mikroBUS add-on board support, wireless co-processor). It may also leave the mikroBUS SPI pins free for the accelerometer; to be confirmed. `beagleplay` is the fallback if the first boot fails, a one-line change.

Done when: `kas checkout` fetches every layer at its pinned commit, and each layer's `layer.conf` is compatible with scarthgap and has its declared dependencies in the set.

(Narrowed Dec 8: this originally also required `kas build kas.yml` to be the only command needed to build the first image. That can only be shown by running the build, so it moved to iteration 2.)

Result: `kas.yml` added. `kas checkout` cloned all five repos and checked each out at its pinned commit (poky Dec 3, meta-openembedded Nov 23, meta-arm Sep 2, meta-ti Nov 13, meta-arago Aug 28, all 2026). A check of each layer's `layer.conf` found every layer compatible with scarthgap and every declared layer dependency present. BitBake has not run yet; the build is iteration 2.
