# CHANGELOG — `rasa.module.library`

Reverse-chronological. Each entry is a version bump.

---

## 0.1.0 — 2026-07-18

Initial ship — a **portable document catalog** (greenfield, author-requested; the
second consumer of the `rasa.module.atlas` catalog chassis and the provenance
backbone of the corpus). Ships the `/library` driver + a deterministic Drive-export
importer at v0.1.0, because the bulk ingest *is* the ask.

### The capability

- **Catalog held documents + mint the citation ids.** One markdown file per *work*
  (FRBR two-level — the work in frontmatter, its copies in a `locations:` block),
  `library/docs/<id-block>/lib-NNNNNN.md`, sharded on the id. The library owns
  document *identity* and carries **no reliability, no confidence, no bytes**.

### Design decisions locked (four-design / two-judge review)

- **`lib-NNNNNN` vs `src-NNNN` — two registries, bridged, one-directional.** When a
  proverbs `src` record's source is a held document it points its existing
  `locator:` at a `lib` id; everything cites **down** (finding → `[S1]` → `src` →
  `lib`); **no `sources:` back-pointer on the lib node**.
- **`lib-NNNNNN` decoupled from the Drive `file_id`** (fixed 6 digits, never
  recycled) — a re-upload/move never breaks a citation.
- **Metadata-only, zero-network ingest** of a *local* Drive export (rclone lsjson
  JSONL first-class, Sheet/CSV fallback); dedup L1 md5 → L2 ISBN/DOI → L3 fuzzy
  work_key (**flagged, never auto-merged**); **idempotent** (a no-op re-import
  rewrites nothing, never renumbers).
- **`collection` facet** in the project-owned seam is the single hard-stop;
  `unfiled` ships present so a bulk ingest never halts.
- **`module.catalog` base extraction DEFERRED** — `requires.elements[]` stays empty
  like every module today; the shared base with atlas waits for a kernel
  dependency-resolver (blueprint retained).
- **The one engine extension over atlas** — `locations:` as a block sequence of maps
  — ships behind a green round-trip fixture.
- **The domain's concerns** (reliability, the redistribution rule for excerpts,
  orphan-locator reconciliation) live in `rasa.domain.proverbs`, never here.

### Ships

- **Spine** — `content/library-rules.md` → `.claude/library-rules.md` (file-replace):
  the file-per-work node, the id scheme, the Drive ingest + dedup, the citation
  contract, the `lib`↔`src` boundary, the INDEX-as-dashboard convention, the one
  collection hard-stop. Distinct filename — no collision with atlas/research/theory.
- **Template** — `content/library-template/doc.md` → `.claude/library-template/`
  (directory-mirror): the single-file per-document skeleton.
- **Skills + converters** — `content/skills/` → `.claude/skills/` (directory-mirror):
  the `/library` driver + the deterministic `lib.py`/`import.py`/`export.py` (stdlib
  only, zero-network), plus the inherited house skills `/sync`, `/promote`,
  `/whoami`.
- **Seam** — `seed/library-canon.md.template` → `.claude/library-canon.md`
  (skip-if-exists): the `collection` taxonomy + store binding + dedup knobs.
- **Index** — `seed/library/INDEX.md.template` → `library/INDEX.md` (skip-if-exists):
  the dashboard (counts + facet + health).
- **Author docs** — `content/README.md` + `content/BUILD_PLAN.md` (opt-in).
- Canon-required files: Apache-2.0 LICENSE, `bin/init`, `bin/check-manifest`,
  SHA-stamped lockfile template, `.gitignore`.

### Notes

- Forked from the `rasa.module.atlas` catalog engine; the frontmatter engine gained
  a block-sequence-of-maps for `locations`, proven by `test/roundtrip_test.py`.
- Standard-library only. XLSX: export the sheet to CSV first.
- Soft cross-references to `rasa.module.atlas` (a site cites `lib`/`src`),
  `rasa.module.research` (a finding's `[S1]` bridges to `lib`), and
  `rasa.domain.proverbs` (owns `src-NNNN`; points `src.locator` at `lib`). None
  hardened into `requires.elements[]`.
- `bin/check-manifest` GREEN; `bin/init` smoke-tested; `test/roundtrip_test.py`
  GREEN. Built locally; not yet pushed. Target repo: `RasaOS/module-library`.
