# CLAUDE.md — `rasa.module.library`

> **Who you are (SA-025).** `rasa.module.library` — the RasaOS module for cataloguing a large document library and minting the stable lib-NNNNNN ids the corpus cites. Substrate: **RasaOS**; role: **module**. On install `bin/init` renders this into `.claude/rasa-identity.md`; `/whoami` composes the full identity with the project's deployment layer.

Per-repo working contract for Claude sessions opened inside this folder. Extends
`~/.claude/CLAUDE.md` and the workspace `rasa.tenant.rasaos` tenant contract; does
not override them. (Referenced by identity, not filesystem path.)

## What you are when you're in this folder

You are working on **`rasa.module.library`** — a `module`-kind Element: a document
catalog that mints the `lib-NNNNNN` ids the rest of the corpus cites. Second
consumer of the `rasa.module.atlas` catalog chassis; sibling to `rasa.module.research`
(findings cite `[S1]` which bridges here) and the proverbs domain (owns `src-NNNN`).

You are working on **the module — the method + machinery — not a document corpus.**
If you find yourself cataloguing a real book, stop — that belongs in a deployment's
`library/`, never in this Element. The one exception is an obviously-placeholder
example in a doc.

## The load-bearing ideas

**1. The library mints ids; it carries no judgment, no bytes.** It owns *document
identity* (`lib-NNNNNN`). **No reliability** (that's the proverbs `src` layer), **no
confidence** (that's a research finding), **no bytes** (it points at Drive). If you
start storing a trust rating or copying files here, stop — wrong layer.

**2. `lib` ↔ `src` are two registries, bridged, one-directional.** `lib-NNNNNN` (a
held document) and `src-NNNN` (an evidence source) are separate; the join is the
proverbs `src.locator → lib` bridge. Everything cites **down**. **Never** add a
`sources:` back-pointer to a lib node — a second join direction is the two-
overlapping-registries failure.

**3. `lib-NNNNNN` is decoupled from the Drive `file_id`.** The file moves/re-uploads;
the id doesn't. Fixed 6 digits, never recycled. This is the whole reason the id
exists — citation stability.

**4. The ingest is zero-network, deterministic, idempotent.** It consumes a *local*
Drive export (rclone JSONL / CSV), metadata-only at v0.1, dedup L1 md5 → L2 ISBN/DOI
→ L3 fuzzy work_key (**flagged, never auto-merged**), and a re-import that changes
nothing rewrites nothing and never renumbers. Keep it stdlib-only.

**5. The `collection` facet is the seam, with one hard-stop.** The controlled
`collection` taxonomy is project-owned `.claude/library-canon.md`. `index`/`export`
hard-stop on an undeclared collection. `unfiled` ships present so a bulk ingest
never halts.

**6. The one engine extension over atlas is `locations:` (block sequence of maps).**
It's the shape atlas didn't need. It ships behind the green round-trip gate
(`test/roundtrip_test.py`) — a dropped/reordered location corrupts a citation.

**7. `module.catalog` is deferred.** `requires.elements[]` stays empty like every
module today; the shared base with atlas waits for a kernel dependency-resolver.
Don't wire a module→module hard edge here.

## Current status — v0.1.0 (ships the `/library` driver)

Ships the spine (`content/library-rules.md`), the collection seam
(`seed/library-canon.md.template`), the single-file doc template
(`content/library-template/doc.md`), the seeded dashboard
(`seed/library/INDEX.md.template`), the `/library` driver + the deterministic
importer/exporter, and the inherited house skills. `bin/check-manifest` GREEN;
`test/roundtrip_test.py` (idempotency + curation-merge + FM multi-location + export
hard-stop) GREEN. Stage-B text extraction + ISBN/DOI enrichment are a v0.2 additive
pass.

## Source of truth

- **Canon** (`rasa.tenant.rasaos` workspace `canon/`) — authoritative. Spec §6
  defines the `module` kind; ELEMENT_CONTRACT.md §7 the install policies.
- **`content/library-rules.md`** — the installed spine (the discipline).
- **`content/BUILD_PLAN.md`** — the spec + the lib/src decision + the version plan.
- **`rasa.json`** — the formal declaration + install manifest.

## Don'ts

- **You are NOT the template, NOT `module.atlas`/`module.research`.** If this contract
  ever describes another Element, that's template-CLAUDE.md drift — flag it.
- **Don't put reliability/confidence on a lib node; don't copy bytes; don't add a
  `sources:` back-pointer.** Cite down, not up.
- **Don't auto-merge a fuzzy duplicate; don't recycle an id; don't renumber on
  re-import.**
- **Don't invent a collection** (export hard-stops); **don't drop an export column**
  (→ `extended`).
- **Don't wire `requires.elements[]`** (defer `module.catalog`); **don't build the
  v0.2 Stage-B enrichment here.**
- **Don't bump `contract_version`.** Stays `1.3.0`; migration is a coordinated
  `bin/lock-sequence`, never a per-element bump.
- **Don't `bin/init` this Element into itself.** `content/` is the source.
- **Don't push from the Cowork sandbox.** Local commit + tag only; the author pushes.

## How a version bump works

- **Patch** — wording/importer bug fix. **Minor (→0.2.0)** — Stage-B extraction/
  enrichment, content near-dup, `link`-writeback polish, a new optional field.
  **Major (→1.0.0)** — node shape + id scheme + seam + ingest contract locked after
  two real verticals; OR the `module.catalog` extraction (adds the first
  `requires.elements[]`, in lockstep with atlas).

Each bump: edit `VERSION` + `rasa.json#version`, write a CHANGELOG entry, run
`bin/check-manifest` **and `test/roundtrip_test.py`**, commit + tag `v<version>`.
Update the workspace `elements/REGISTRY.md` + `elements/CHANGELOG.md` (track #2) + a
line in `canon/AUDIT.md`.
