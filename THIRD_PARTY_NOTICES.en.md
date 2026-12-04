# Third-party materials and licensing boundaries

[English](THIRD_PARTY_NOTICES.en.md) · [中文](THIRD_PARTY_NOTICES.md)

Root `LICENSE` is the public AGPL-3.0-only license for ThinkReel's original code. The [commercial EULA translation](LICENSE.commercial.en.md) describes a separately agreed alternative; the Chinese original controls. Neither overrides previously granted third-party rights. This inventory records known upstream notices in current source; it is not a full dependency license audit.

| Material | Existing ownership/license | Included material |
| --- | --- | --- |
| `app/engine/core/config.py`, `factory.py` | Copyright (c) 2025 Beijing Volcano Engine Technology Co., Ltd. and/or its affiliates.; Apache-2.0 | File headers and complete license below |
| `app/engine/sandbox/`: `base_sandbox.py`, `daytona_sandbox.py`, `e2b_sandbox.py`, `local_sandbox.py`, `volc_sandbox.py`, `utils/volc_open_api_client.py` | Same; Apache-2.0 | File headers and complete license below |
| `app/engine/utils/config_utils.py`, `logger.py` | Same; Apache-2.0 | File headers and complete license below |
| `app/engine/skills/library/seedance-generation/` | Workflow adaptation of byted-seedance-video-generate; Apache-2.0 | Its `SOURCES.md`, `LICENSE.txt` |
| React, React DOM, Scheduler and bundled frontend dependencies | Original licenses; React family MIT; existing license comments retained in builds | Installed package LICENSE files and MIT text below |
| Other Python/frontend dependencies | Each package's own license; not replaced by project licensing | `pyproject.toml`, locks, installed metadata and license texts |
| Narration in `docs/demo/` | Synthesized using installed macOS voices; no voice models/system software included; their conditions are not replaced by AGPL/commercial EULA | [Demo provenance](docs/demo/README.en.md) |

The full Apache-2.0 text is included at [LICENSE.txt](app/engine/skills/library/seedance-generation/LICENSE.txt). Preserve existing headers and source notices. Mark modifications to upstream files as their license requires; retain upstream NOTICE files when supplied and required. Commercial provenance markers are added only to original-code copies without those upstream notices.

Bundled React, React DOM and Scheduler retain this MIT notice:

Copyright (c) Meta Platforms, Inc. and affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.

Source delivery excludes `.venv` and `node_modules`. Installing dependencies obtains independent packages and licenses. Distributing environments, containers or further dependencies requires complete license/NOTICE materials for what is actually distributed; this file alone does not establish full compliance.
