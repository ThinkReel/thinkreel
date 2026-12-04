# Commercial source licensing and buyer delivery

[English](source-licensing.en.md) · [中文](source-licensing.md)

The public [AGPL-3.0-only](../LICENSE) version permits commercial use, charging and compliant redistribution. The authorized owner separately offers a [commercial EULA](../LICENSE.commercial.en.md), applicable only by effective order: license rather than ownership sale; non-exclusive, non-transferable and revocable as agreed; no unauthorized resale, sublicensing or third-party source access. The Chinese EULA controls.

The commercial path permits the licensee's own deployment, modification and services without source delivery. Video output is not directly covered by source no-distribution clauses. External distribution of software, wheels or source-containing images under this path needs separate authorization; independent AGPL rights remain unaffected. A matching provenance marker or resale does not alone establish a breach: verify the version and license path. [Third-party rights](../THIRD_PARTY_NOTICES.en.md) remain intact. See [attribution/evidence boundaries](ip-protection.en.md).

Written orders should specify entities, term, deployment scope, support, law and disputes. Packing requires actual legal names and an order number; the tool does not verify identity or replace contracting. Present terms and prominent restrictions, obtain verifiable acceptance, then deliver. Retain order, acceptance, payment and original archive. Confirm the agreement/evidence approach against jurisdiction, ownership and sales model; a source marker or unilaterally generated certificate is not conclusive enforcement proof.

## Generate a buyer archive

Replace these sample entities with actual order details:

```bash
bash bin/deliver_source.sh pack \
  --buyer-id buyer-0001 \
  --licensee "Example purchasing entity" \
  --licensor "Example licensing entity" \
  --order-id order-20261124-0001
```

Output: `dist/source/thinkreel-source-<random-delivery-id>.tar.gz`. Every delivery gets a new ID and independent record, including repeat delivery to one buyer.

| Included item | Purpose |
| --- | --- |
| `LICENSE`, `LICENSE.commercial.md`, third-party notices and original licenses | Preserve public, commercial and upstream rights separately; order/certificate refer to commercial terms |
| `LICENSE_CERTIFICATE.json` | Associate entities, order, delivery ID and date; not proof of acceptance |
| `DELIVERY_MANIFEST.json` | Per-file SHA-256 inventory for verifying the original package |
| End comments in three original-code files | Delivery ID plus distinct HMAC-derived tags; no logic changes |

Markers go into delivery copies of `app/server/bootstrap.py`, `app/domain/__init__.py` and `frontend/src/api/client.js`. They can be found/deleted and are not tamper-proof protection. Packing does not modify the working tree, variables, control flow or upstream notices, send telemetry or remotely stop services. Rebuilding the frontend may remove comments; its tags support source comparison, not guaranteed compiled retention.

Only explicitly listed directories/root files are included. `.env`, runtime data, virtual environments, `node_modules`, caches, build directories and registries are excluded; source-tree symlinks are rejected. Configuration is included, so inspect for credentials/customer details accidentally written into source. Build the frontend first if updated prebuilt pages are required.

`bash bin/package.sh` includes licenses in ordinary wheels but adds no buyer tags. Build a tagged wheel from the buyer-specific source copy. Including the public license does not turn public code into exclusive property or technically prevent lawful redistribution. See [licensing](licensing.en.md) for scenarios and contribution rights.

## Private registry and comparison

`data/licensing/secret.key` is random; `data/licensing/<delivery-id>.json` stores buyer ID, order, tags, file/archive hashes and HMAC integrity. New key/record files use `0600`. Buyer mappings do not enter source comments; secret/registry stay outside delivery. Back up the entire private registry separately. Losing its key affects validation; existing records without a key cause refusal to create a substitute.

```bash
# Inspect an archive without executing source or extracting to disk.
bash bin/deliver_source.sh trace /path/to/suspected-source.tar.gz

# Compare a source directory you have safely obtained.
bash bin/deliver_source.sh trace /path/to/suspected-source

# Global --registry precedes the subcommand.
bash bin/deliver_source.sh --registry /path/to/private-registry \
  trace /path/to/suspected-source.tar.gz
```

Reports include matched delivery IDs, internal buyer IDs, orders, tag locations and identical-file counts. Mixed tags from several buyers produce multiple matches. Tags can be copied to unrelated code, so they are leads; no match does not prove absence of leakage. HMAC detects registry tampering while the key remains secret but proves neither trusted time nor independent witnessing. Preserve acquisition source, time, page, originals and hashes; evaluate contracts and other evidence before attributing liability.

```mermaid
flowchart LR
  A["Original source / upstream licenses"] --> B["Buyer-specific packing"]
  C["Accepted order and license"] --> B
  B --> D["Archive and comment markers"]
  B --> E["Local private registry and key"]
  F["Suspected resale source"] --> G["Offline comparison"]
  E --> G
  G --> H["Provenance leads and contract evidence"]
```

Maintainer-local offline regression, without real buyer delivery or model calls:

```bash
.venv/bin/python -m scripts.verify_source_delivery
```
