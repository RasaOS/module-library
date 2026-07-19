# `rasa.module.library` — Specification & Design Record

**Status:** v0.1.0 = the spine + seam + template + the `/library` driver + the
deterministic ingest/export + the round-trip gate. Author-time design record behind
the installed spine (`content/library-rules.md`).

---

## Why this module exists

Requested directly by the workspace author (2026-07-18): index a library of
2,000–5,000 digital books/documents held in Google Drive, so every site
(`module.atlas`), finding (`module.research`), and theory (`module.theory`) can cite
a document unambiguously. It is the **second consumer of the catalog pattern**
`rasa.module.atlas` established, and the **provenance backbone** of the corpus.

Greenfield / author-requested (like atlas), so the extract-after-proof gate does not
apply to the module itself; and like atlas (unlike theory) it ships its `/library`
driver at v0.1.0, because the bulk Drive ingest *is* the ask.

## The two forks, resolved

**① `lib-NNNNNN` vs `src-NNNN` — two registries, bridged (not one, not a subset).**
The four-constraint proof (cardinality, type-union, storage obligation, join-reason)
rules out "same registry"; "subset" gives the wrong population rule. So: `lib`
(a held *document*) and `src` (an evidence *source*, proverbs-owned, carrying
reliability) are **separate**, joined by the **existing** `src.locator` field — when
a `src`'s source is a held document, its `locator:` points at a `lib` id. Everything
cites **down** (`finding → [S1] → src → lib`); the join is **one-directional** (no
`sources:` back-pointer on a lib node — a second direction is the two-overlapping-
registries failure in miniature). Reliability reaches a document only down the stack;
the library invents no third trust axis, preserving `reliability ≠ confidence`.

**② Extract `module.catalog` now — DEFER.** Library is the second catalog consumer,
but a shared base would be the fleet's **first module→module hard dependency**, which
assumes a kernel dependency-resolver that is **not built**. So ship library
self-contained, `requires.elements[]` empty (like every module today). The atlas
symbol-level cut table is retained as the extraction blueprint; wire it only after
the resolver exists (timed to atlas's reserved v0.2.0), when re-basing is additive
behind a frozen installed surface. Building library standalone first is also what
*reveals* its real shape — the `locations` block-sequence is a base-extraction input
(a third divergence axis, alongside citation-role and id-scheme, that only a second
consumer surfaces).

## The document node

One markdown file per **work** — FRBR collapsed to two levels: the **work** in
frontmatter, its **copies** in a `locations:` block sequence. Sharded
classification-free on the id, blocks of 1000 (`library/docs/<id-block>/lib-NNNNNN.md`);
at 5k docs that is 5 shard dirs. `collection` is a field, never a folder.

`lib-NNNNNN` — 6-digit fixed width (catalog-family), decoupled from the volatile
Drive `file_id` (the whole point: a re-upload/move never breaks a citation),
`highest+1`, never recycled, immutable, filename == id.

## The Drive ingest

**Zero network.** Consumes a *local* export the user produces:
`drive-export.jsonl` (rclone lsjson `--hash`, first-class — carries `md5`) or a
Sheet/CSV (fallback). A pure `rows → entries` transform. **Metadata-only at v0.1**
(title/author/year from filename + export). A Stage-B v0.2 pass (text/embedded
metadata + ISBN/DOI enrichment) runs where the bytes are readable, provenance-tagged
via `field_source`, never clobbering a `manual` field.

**Dedup** — union-find over two relations: same `md5` (same bytes) OR same strong
work-signature (ISBN/DOI, or a `work_key` **corroborated by author + year**) → one
work. A bare/author-less `work_key`, or any fuzzy/exact title match across works not
auto-merged (≥ the seam `title_similarity` threshold) → **flagged** as a
duplicate-candidate, never auto-merged (two different works often share a title).
**Skips** (reported, non-fatal): Google-native docs, trashed files, id-less rows; one
bad row/line never aborts the batch.

**Idempotency (the citation-stability contract)** — re-import matches `md5 →
file_id → ISBN/DOI` (a bare `work_key` is too weak to re-join), merges locations in
place (update by `file_id`,
append new, never drop a known copy), and **rewrites nothing when nothing changed**
(never renumbers). A merge preserves every authored field (biblio, `collection`,
`status`, `tags`, `[D]` overlays); only `locations`/`provenance`/`extended` come
from the export.

## The citation contract

A stable, greppable, resolvable token per work, frozen once: `lib-NNNNNN` (backlink
via `rg`), inline biblio (`title`/`authors`/`year`), a resolvable primary location,
and a locator grammar (`#p137` · `#ch4` · `#loc880` · `#%42`). A location's
`md5`/`checksum_sha256` lets a citation be verified to still point at the same bytes.

## Skills

- **v0.1.0** — `/library` (`import`, `new`, `dedup`, `index`, `export`, `cite`,
  `resolve`, `link`) + the inherited house skills.
- **v0.2.0 (behind the gate)** — Stage-B text extraction + ISBN/DOI enrichment,
  content near-dup (MinHash), writing `lib-NNNNNN` back into Drive `appProperties`,
  and (family-level) the `module.catalog` extraction once the resolver ships.

## The one engine extension

The atlas frontmatter engine handles scalars, flow lists, and one-level nested maps;
`locations:` is the one shape it lacked — a **block sequence of maps**. It ships
**only behind a green round-trip fixture** (`test/roundtrip_test.py`): a silently
dropped or reordered location corrupts a citation's resolve-to-bytes.

## Version plan

- **v0.1.0 (this)** — spine + seam + template + `/library` + ingest/export + the
  gate. `bin/check-manifest` GREEN; `bin/init` smoke-tested; `test/roundtrip_test.py`
  GREEN. Local commit + tag; push is the author's.
- **v0.2.0** — Stage-B enrichment, content near-dup, `link` writeback, seam hardening
  after the first real 2–5k ingest.
- **v1.0.0** — node shape + id scheme + seam + ingest contract locked after two real
  verticals; OR the `module.catalog` extraction (the first `requires.elements[]`, in
  lockstep with atlas).

## How `domain.proverbs` composes it

The domain adds a **second** `requires.elements[]` floor (`rasa.module.library
>=0.1.0`, a minor additive bump). The library owns *document identity*; the domain
owns *how a document becomes evidence* — its `src-NNNN` records point `locator:` at
`lib` ids, it adds the **reliability** judgment (never on the library), the
**redistribution rule** for committed excerpts (never on the library — it holds no
bytes), and an orphan-locator reconciliation sweep (grep `src-*` for `locator:
lib-*`, report, never silently repair). The 2–5k docs are ingested into the
**deployment** (the proverbs-corpus project), never the Element.

## First consumer

- **`rasa.domain.proverbs`** — the reference consumer; requires this module and
  bridges its `src` registry into it.
