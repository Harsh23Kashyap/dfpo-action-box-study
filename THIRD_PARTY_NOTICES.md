# Third-party notices

Started in the site stage (stages 14 to 16) and checked against the release allowlist at the handoff stage (stage 19).

## Code this study runs

- dfPO, mpnguyen2/dfPO at commit 9dc65e7, MIT License, "Copyright (c) 2024". Vendored in `src/dfpo_upstream/` with its `LICENSE.md`; the one change (a removed commented-out block in `memory.py`) is recorded in `src/dfpo_upstream/VENDORED.md`.

## Python dependencies (installed by `uv sync --frozen`, not shipped)

License fields read from the installed package metadata in `environment/.venv` (30 packages):

- MIT: stable-baselines3 2.9.2, sb3-contrib 2.9.2, gymnasium 1.4.0, Farama-Notifications 0.0.6, filelock 4.3.2, iniconfig 2.3.1, pluggy 1.7.0, pytest 9.2.0, setuptools 84.2.1.
- BSD (2- or 3-clause): numpy 2.4.6 (also 0BSD, MIT, Zlib, CC0-1.0 parts), scipy 1.17.1, pandas 3.1.2, shapely 2.2.0, cloudpickle 3.1.3, fsspec 2026.9.0, networkx 3.6.1, ImageIO 2.38.2, Jinja2 3.1.6, MarkupSafe 3.0.4, mpmath 1.3.0, sympy 1.14.0, Pygments 2.21.0, python-dateutil 4.0.0.
- torch 2.15.0: Apache-2.0 with BSD, MIT, BSL-1.0, ISC and Zlib parts.
- Apache-2.0: opencv-python-headless 5.1.0.95, tzdata 2026.6; packaging 26.4 (Apache-2.0 or BSD-2-Clause).
- Other: pillow 13.0.0 (MIT-CMU), typing_extensions 4.16.0 (PSF-2.0), pygame 2.6.1 (LGPL; imported by the upstream environments, installed separately from PyPI and not modified or shipped).

None of these requires a license other than MIT for the code written here.

## Website

Shipped in `website/dist/`:

- Archivo, SIL Open Font License 1.1, Copyright 2020 The Archivo Project Authors (https://github.com/Omnibus-Type/Archivo). Latin subset, from the npm package `@fontsource-variable/archivo` 5.3.0.
- Literata, SIL Open Font License 1.1, Copyright 2017 The Literata Project Authors (https://github.com/googlefonts/literata). Latin subset, from `@fontsource-variable/literata` 5.3.0.

Build tools only, not shipped: Vite 7.3.8 (MIT), TypeScript 5.9.3 (Apache-2.0), esbuild 0.28.2 (MIT), Rollup 4.69.1 (MIT), PostCSS 8.5.34 (MIT). Exact versions are in `website/package-lock.json`.

## Design review method

- Unslop by Damir Sokolovsky (https://x.com/heydamir, https://heydamir.design/unslop), licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/), commit 620163e. Its SKILL.md and references/signs.md were used as the checklist for the screenshot review in `website/UNSLOP_REVIEW.md`. No Unslop text, code or image is copied into the site; the review quotes sign names in short form.
