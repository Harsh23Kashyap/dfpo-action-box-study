# Vendored upstream files

Source: https://github.com/mpnguyen2/dfPO at commit 9dc65e7d253bd99abe48f3bdff5268b50a40dbff, MIT license (LICENSE.md in this folder, "Copyright (c) 2024").

Copied unchanged (sha256 of the upstream file and of the copy are equal):

| File | sha256 |
|---|---|
| envs/bbo.py | 0cc236e69c2f5de320876b72e92f00b98e968c9ac165fce4da20cf721e560e2a |
| envs/surface.py | 158e7f2f8376c0ab50c87ebe00e5bb2c1f834e13902c9c0efa7cfbe2b243bb28 |
| envs/grid.py | 58b62ddcbf25030eb7c84302239a4a93d61de2a900c4e597ef11112f14bd9c5f |
| policy.py | f837e07037b0e2814bffe30bb636b89f564d861ba75f7374c5aeb393d74c43e9 |
| query_system.py | d37dae9fb20e2a274e45545dc6abcfd0321109301ecfc1e64799d36082dadd46 |
| common_nets.py | 388c34782584516c0614e256b62c4df4086a725d97e48e193f47927bac84f246 |
| params.csv | 98018b05d0be866ee6f48fc1915f0812abbb31b2afe2395645595d7966346d26 |
| arch.csv | e0a61caa692166ccf2e5225028bc724211e91523b0e6fc01076d9c6c2d5f9db2 |
| benchmarks/arch.csv | 8732335f0857be504865cf86ef4f53ffb89f595190c1614c2cf56f24b17a3328 |
| LICENSE.md | e0282bf499d78bafcdb1110b466c877ed8abeb0776fccd3bc94b0f5e68bce33d |

Changed:
- `memory.py`: three commented-out lines in `get_samples` (upstream lines 80 to 82) are removed so that the package passes the comment scanner; no code line changed and the parsed syntax tree is identical. Upstream sha256 460a2ed90e2f32cfc981c8698ebb42de6dbdabd88431f9998dff69fcecde05f1, ours 35c6aa01c3276945f67ce0f9213c0565b02c00de43414021d7126d9b3c1300b5. Changed on 2026-12-01 at 01:52 IST, before the development run `results/dev/run-001` started.
- `envs/__init__.py` is a one-line replacement. The upstream file imports `envs.molecule`, which imports PyRosetta at module level; this study does not use the molecular task.

Not copied: `train.py` (b2c2b65f83821875989f6dd152344571c719f2dbd7454a07be412d20e085ef20) and `test.py` (21a1f3e6f28f7b8e13dc982d784e2109e433a6ec0b841b3c3780895adc27dff5) import `utils.py`, which imports PyRosetta. `src/study/core.py` restates their training loop (`optimize_net`, `train`) and evaluation loop (`test_model_through_vals`) line for line, with three changes: seeds are set explicitly, the environment's initial-state generator is seeded per training seed instead of the fixed 42, and outputs go to explicit paths. `tests/test_core.py` checks the restated loop against the upstream sources.
