# Vendored: tcu_core 1.0.0

| Field | Value |
|---|---|
| Source | `02-virtual-stm32-control-unit/tcu_core/` in this repository (P2, same author, MIT) |
| Tag | `tcu-core-v1.0.0` |
| Content | `include/`, `src/`, `VERSION` |
| Method | `git archive tcu-core-v1.0.0 02-virtual-stm32-control-unit/tcu_core` (byte-for-byte, no edits) |
| Integrity | `vendor/SHA256SUMS` and a byte-for-byte comparison with the source folder, both in `tests/test_vendor.py` |

Rules: the vendored files are never edited here. A change to the controller is made in the source project,
released with a new version tag, and vendored again. The C API version (`tcu_api_version()`) is checked at load time
by `sil/tcu_ffi.py` and must have MAJOR = 1.
