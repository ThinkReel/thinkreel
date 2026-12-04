# Contributing

[English](CONTRIBUTING.en.md) · [中文](CONTRIBUTING.md)

We welcome bug reports, documentation improvements and focused changes. Include reproduction steps, mode, OS and versions in bug reports; remove credentials and personal information from logs. Discuss larger changes in an issue first.

## Development

```bash
bash bin/install.sh --extra dev
bash bin/frontend.sh build
bash bin/run.sh
```

Use Python 3.12–3.13, Node.js 22, uv and FFmpeg with libass plus CJK fonts. See the [deployment guide](docs/deployment.en.md). For frontend development run `bash bin/frontend.sh dev` with the backend on port 8000.

Choose checks relevant to your change and preserve upstream notices:

```bash
.venv/bin/ruff check app scripts
npm --prefix frontend run check
bash bin/source_notices.sh
```

Each project-authored source file has two-line SPDX and copyright notices covering the whole file. Author details and contacts are recorded in [AUTHORS.en.md](AUTHORS.en.md), with ThinkReel attribution retained in source. Use `bash bin/source_notices.sh --write` for new project-authored files, then check again. JSON, prompts, SQL baselines and upstream files use adjacent `.license` files to preserve content, migration checksums and existing notices. The maintainer attribution defaults to the repository's Git identity, `ThinkReel <thinkreel@163.com>`. External contributors must preserve their own attribution and actual ownership; coordinate additional notices with maintainers rather than using the maintainer's identity.

The [script guide](scripts/README.en.md) describes maintainer integration checks. Some `verify*` scripts and temporary previews are local tools, not required files in a public checkout. Avoid paid model requests during testing.

## Comment style

Write explanatory comments in project-authored code, scripts and configuration in Chinese followed by English. Use adjacent lines for short comments and separate paragraphs for longer explanations and docstrings. Keep both languages equivalent, preserve indentation and wrap at natural boundaries. Move long inline explanations above their code or configuration entry and keep one copy of each example.

Keep SPDX and copyright headers compact. Preserve shebangs, encoding declarations, type-checking and formatting directives as required by their tools. Do not rewrite upstream originals or managed SQL baselines/migrations for translation; add companion documentation to preserve original content and checksums. Prompts, API messages and other runtime strings are not comments.

See the [SQL comment reference](docs/sql-comments.en.md) and [upstream code reference](docs/upstream-comments.en.md).

```python
# 先校验所有变更，避免保存部分状态。
# Validate all changes before saving to avoid partial state.
validate_changes(changes)
```

## Contribution licensing

The public version uses AGPL-3.0-only. Code and documentation contributions require explicit acceptance of the [CLA](CLA.md) before merging so the project can offer alternative commercial licenses. You retain copyright; the grant includes proprietary sublicensing. A DCO alone is insufficient.

Complete the PR template, explicitly accept the agreement and identify third-party material. Maintainers retain acceptance records and agreement versions. Contributions without acceptance are not merged. Bug reports and general discussion do not require a CLA.
