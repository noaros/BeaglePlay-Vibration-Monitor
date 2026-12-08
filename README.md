# Zephyr-Vibration-Monitor

**Goal (in progress, not yet built):** an edge AI vibration monitor on STM32L5 (Zephyr, TFLite Micro). An int8 autoencoder, trained only on normal vibration data, runs on the device and aims to detect two fan faults, an imbalanced blade and a blocked intake. Results will report detection rate for each fault, false-alarm rate, inference time, and flash and RAM use, compared against a simple vibration-level threshold.
