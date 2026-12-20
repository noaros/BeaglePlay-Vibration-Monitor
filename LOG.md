# Project log

A dated record of what was done on this project, with emphasis on problems hit and how each was handled. Newest entries at the bottom. Host-specific details (paths, user names, network details) are left out on purpose.

Format: each entry lists **Done**, **Problems** (symptom, cause, fix or workaround, status) and **Next**.

---

## 2026-12-20: Restart from scratch, iteration 1 (pin the layers)

The project restarts from an empty repo (README with the goal only). Nothing is carried over from the earlier attempt's files; only the shared Yocto download and sstate caches on the build host are reused, since they hold upstream sources and build outputs that BitBake re-validates by checksum.

**Done**
- Removed the earlier attempt's working tree from the build host to free disk space (it had a 14 GB `build/` folder).
- Wrote `kas.yml` fresh: Yocto scarthgap (5.0 LTS), machine `beagleplay-ti` (TI's `linux-ti-staging` kernel), image `core-image-minimal`.
- Kept the layer set to the minimum the first boot needs: poky (`meta`, `meta-poky`), meta-arm (`meta-arm`, `meta-arm-toolchain`, required by meta-ti-bsp) and meta-ti (`meta-ti-bsp`). meta-openembedded and meta-arago (for ONNX Runtime) are left out until inference is added.
- Pinned each layer to the scarthgap head as of today:

  | Layer | Commit |
  |---|---|
  | poky | `682da15a` |
  | meta-arm | `0a4b911d` |
  | meta-ti | `1b07747a` |

- Added `rm_work` to keep `build/` small (disk on the build host is limited).
- Added `.gitignore` for the build folder and the layer checkouts kas makes.

**Problems**
1. *poky over `git://` timed out.* `git ls-remote git://git.yoctoproject.org/poky` hung past 60 s, while the same server answered at once over HTTPS. Cause: likely the git protocol port (9418) is blocked or filtered on this network. Fix: every layer URL in `kas.yml` uses `https://`. Status: resolved.
2. *Low disk space.* The build host had 24 GB free, less than a from-scratch build needs (about 14 GB build folder plus caches). Fix: removed the earlier attempt's tree (15 GB freed, 38 GB free after) and enabled `rm_work`. Status: resolved for now; watch it as layers are added.

**Next**
- Build `core-image-minimal` in the kas container (iteration 2).
