# Attribution and infringement evidence

[English](ip-protection.en.md) · [中文](ip-protection.md)

## Source notices

Project-authored source uses two-line SPDX and copyright headers. [Authors](../AUTHORS.en.md) records `ThinkReel <thinkreel@163.com>`, matching the repository's Git identity. This is public attribution, not proof of legal ownership; commercial orders must identify the actual authorized legal entity. External contributors and upstream materials retain their own rights.

Python, Shell, JS/JSX, CSS, HTML, YAML, TOML and configuration source use headers covering the whole file. Repeating notices on every line adds no protection and can break multiline strings or Shell continuations.

```python
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-ThinkReel-Commercial
# Copyright (c) 2026 ThinkReel
```

JSON cannot contain comments, prompts should not contain attribution metadata, and executed SQL baselines must retain hashes. Use adjacent `.license` files, such as `examples/brief.json.license` and SQL baseline sidecars (use actual filenames in the directory). Original upstream files remain intact with Apache-2.0 and original copyright in sidecars. Do not claim authorship of builds, dependencies, locks or binaries. Frontend builds retain source license comments; Python packages carry original licenses and sidecars.

```bash
# Check coverage; missing notices in new source return nonzero.
bash bin/source_notices.sh

# Add project notices without replacing upstream notices.
bash bin/source_notices.sh --write

# For an authorized identity change, also update AUTHORS.md and CI defaults.
SOURCE_AUTHOR='Your public attribution' SOURCE_COPYRIGHT_HOLDER='Authorized copyright holder' \
  bash bin/source_notices.sh --write --replace-identity
```

The tool checks coverage/consistency, not identity or the entire dependency tree's legal status. The unified attribution applies only to the managed original source. Record new external authors and permissions and extend checks rather than overwriting their attribution. Different existing identities are rejected by default; `--replace-identity` is only for maintenance after ownership verification.

## What can be detected

**Commercial use alone is not infringement.** AGPL permits commercial use and charging. Selling videos, subscriptions or hosting is insufficient evidence of a violation. Check license/Corresponding Source duties for covered distributions, section 13 offers for modified network services, and any applicable separate commercial agreement.

| Technique | Evidence it can provide | Limits |
| --- | --- | --- |
| Buyer-specific delivery IDs, HMAC tags, private registry | Associate obtained source with a recorded delivery; check registry integrity | Tags can be removed/copied; a match alone does not prove buyer liability |
| SHA-256 and source similarity | Identify unchanged copying or reuse | Public/upstream code also matches; not unique buyer attribution; similarity tooling is not implemented |
| Public repositories, frontend assets and sales-page monitoring | Discover missing notices, sales leads and suspected reuse | Only public materials; private deployments/backend code generally invisible; automated monitoring is not implemented |
| Signed commercial entitlement files or disclosed authorization service | Check entity, version, term and scope; record authorization-service use | Editable source can bypass it; offline signatures cannot prove deployment counts; entitlement/service checks are not implemented |
| Visible/invisible output watermarks | Help identify tools or delivery provenance | Reencoding/editing can destroy them; tool use is not infringement; output watermarking is not implemented |

The implemented capability is **offline source-delivery provenance and a hash registry**. There is no automatic commercial-use detector, runtime telemetry, remote shutdown, license server or continuous web monitoring. An open-source client cannot contain an undeletable commercial-use probe or reliably reveal unknown private deployments. Legitimate public-license use cannot be restricted by extra commercial checks.

## Existing provenance tool

Prepare the buyer order and acceptance records, then use [source delivery](source-licensing.en.md). For suspected resale, preserve the acquisition source, page, time and original files; do not run the source:

```bash
bash bin/deliver_source.sh trace /path/to/suspected-source.tar.gz
```

The tool reads the local `data/licensing/` registry and reports delivery IDs, internal buyer IDs, orders and marker locations. No match does not exclude modifications or removed tags; shared public hashes do not uniquely identify a buyer. Remove buyer information, internal order details and secrets from evidence before publishing.

Suggested sequence: preserve versions/ownership → retain accepted orders → buyer-specific delivery → monitor public channels → preserve obtained originals → offline comparison → verify the license/contract → decide next steps from complete evidence. Copyright registration, version deposits and trusted timestamps can supplement evidence, but do not automatically establish infringement.
