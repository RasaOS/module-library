# `rasa.module.library` — content

What this module ships and where it installs. Author-time documentation (not
installed into consumer projects).

## The one-liner

The **library** module: a portable document catalog that mints the stable
`lib-NNNNNN` ids the corpus cites — one file per work, a metadata-only Drive-export
ingest with dedup, and a CSL-JSON / BibTeX bibliography projection.

## What installs where

| Source | Installs to | Policy | What it is |
|---|---|---|---|
| `content/library-rules.md` | `.claude/library-rules.md` | file-replace | The spine — the file-per-work node (`lib-NNNNNN` + the `locations` block), the Drive ingest + dedup + idempotency, the citation contract, the `lib`↔`src` two-registry bridge, the INDEX-as-dashboard convention, the one collection hard-stop. Distinct filename (no collision with atlas/research/theory). |
| `content/library-template/` | `.claude/library-template/` | directory-mirror | The single-file per-document skeleton (`doc.md`) `/library new` instantiates. |
| `content/skills/` | `.claude/skills/` | directory-mirror | The `/library` driver + the deterministic Python (`lib.py`/`import.py`/`export.py`, stdlib only, zero-network) + the inherited house skills (`/sync`, `/promote`, `/whoami`). |
| `seed/library-canon.md.template` | `.claude/library-canon.md` | skip-if-exists | **The seam** — the `collection` taxonomy (the one thing that varies), the store URL binding, and dedup knobs. Export/index hard-stop on an undeclared collection. |
| `seed/library/INDEX.md.template` | `library/INDEX.md` | skip-if-exists | The dashboard (counts + facet + health). Also creates the `library/` root. |
| `seed/rasa.lock.json.template` | `.claude/rasa.lock.json` | init-only-with-sha | Connection-Contract lockfile, SHA-stamped at init. |
| `seed/rasa-deployment.md.template` | `.claude/rasa-deployment.md` | skip-if-exists | The deployment identity layer (SA-025); project-owned. |

## The capability

**Catalog held documents + mint the ids everything cites** — one light `lib-NNNNNN.md`
per work (bibliographic metadata in frontmatter, the copies in a `locations:`
block), a project-owned `collection` facet, a lossless metadata-only Drive-export
ingest with L1–L3 dedup, and a bibliography that is a projection of the generated
CSL-JSON catalog. Ships **zero subject content**.

## The converters

`content/skills/library/` ships runnable Python (standard library only):

- `lib.py` — the id scheme, the frontmatter engine (forked from atlas + the
  `locations` block-sequence-of-maps), the document reader/writer, `work_key` +
  `normalize_isbn`, the collection-seam loader.
- `import.py` — Drive export (JSONL/CSV) → work records; union-find clustering +
  L1–L3 dedup; idempotent, merge-preserving re-import; skip filters.
- `export.py` — CSL-JSON `catalog.jsonl` + `bibliography.md` + `library.bib`;
  hard-stops on an undeclared collection.

## The shape

Toolkit module, `requires.parent_kind: [domain, tenant]`, `requires.elements[]`
empty. Soft cross-refs to `rasa.module.atlas`, `rasa.module.research`, and
`rasa.domain.proverbs` — none hardened.

## See also

- [`BUILD_PLAN.md`](BUILD_PLAN.md) — the full spec + design record.
- `content/library-rules.md` — the installed spine.
- `../module-atlas/` — the catalog chassis this forks.
- `../domain-proverbs/` — owns `src-NNNN`; the `lib`↔`src` bridge.
