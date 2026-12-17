# Reference data from P2

`p2_host_nominal.truth.csv` and `p2_host_disturbance.truth.csv` are the plant truth logs written by P2's host
simulation (`tcu_sim <scenario> --truth`). They were taken with
`git show tcu-core-v1.0.0:02-virtual-stm32-control-unit/results/host/<scenario>.truth.csv`, unedited. SHA-256 sums are
in `SHA256SUMS`. `tests/test_harness.py` replays both runs through this harness (P2-compatible plant mode) and
requires every row to match at the printed precision.
