# Rasa · Module · Library

**Canonical name:** `rasa.module.library`
**Repo / folder:** `module-library`
**Kind:** `module` (canon Spec §6)
**Contract:** Element Contract v1.3.0
**Version:** 0.1.0 (spine + seam + template + the `/library` driver + deterministic ingest)
**Status:** Built locally; not yet pushed. Target: `RasaOS/module-library`.

## What this is

A portable **document catalog**, mountable into any domain or orchestrator. It
catalogs a large personal library of held documents — designed for the
2,000–5,000-document Google-Drive case — and **mints the stable `lib-NNNNNN` ids
the rest of the corpus cites**. Second consumer of the
[`rasa.module.atlas`](../module-atlas/) catalog chassis.

Its one idea: the library owns **document identity**. It carries **no reliability**
(a source property — the proverbs `src` layer), **no confidence** (a claim property
— a research finding), and **no bytes** (it points at Drive). Its job is to give
every held work one stable, resolvable id.

## The document node

One markdown file per *work* (FRBR two-level — the work in frontmatter, its copies
in a `locations:` block), sharded on the id:

```
library/
  INDEX.md                          # dashboard + collection facet + health (NOT a per-doc table)
  catalog.jsonl · bibliography.md   # the real rollup (CSL-JSON + a projection, generated)
  docs/
    004000-004999/
      lib-004217.md                 # the work (title/authors/year/isbn/collection) + locations (copies)
```

- **`lib-NNNNNN`** — minted, fixed 6 digits, never recycled, **decoupled from the
  Drive `file_id`** so a re-upload/move never breaks a citation.
- **`collection`** — a project-owned facet (a frontmatter field, never a folder), the
  seam's single hard-stop.

## The Drive-export ingest (zero network)

The sandbox can't reach Drive, so the importer consumes a **local export you
produce**: `rclone lsjson --hash --recursive "gdrive:Library" | jq -c '.[]' >
drive-export.jsonl` (first-class), or a Sheet/CSV (fallback). Deterministic stdlib
Python, **metadata-only at v0.1** (title/author/year from filename), dedup L1 `md5`
→ L2 ISBN/DOI → L3 fuzzy `work_key` (flagged, never auto-merged), **idempotent**
(a re-import that changes nothing rewrites nothing, never renumbers).

## The citation stack (everything cites down)

```
finding (F3) → [S1] (research shelf) → src-0012 (proverbs; reliability) → lib-004217 (library; bytes-pointer)
```

`lib-NNNNNN` and `src-NNNN` are **two registries bridged by one directional field**:
when a `src` record's source is a held document, it points its existing `locator:`
at a `lib` id. Strictly one-directional — no `sources:` back-pointer on a lib node.

## The `/library` skill

| Op | Does |
|---|---|
| `import <export>` | Drive export → deduplicated work records (idempotent) |
| `new` / `dedup` | scaffold a work; re-run the fuzzy duplicate pass |
| `index` | regenerate the dashboard (hard-stop on undeclared collection) |
| `export [csl\|bibtex\|both]` | `catalog.jsonl` (CSL-JSON) + `bibliography.md` + `library.bib` |
| `cite` / `resolve` / `link` | render a citation; id→URL; write the `src.locator` bridge |

Plus the inherited house skills `/sync`, `/promote`, `/whoami`.

## Design notes

- `requires.elements[]` is **empty** — `module.catalog` (a shared base with atlas)
  is deferred until a kernel dependency-resolver exists (blueprint retained).
- The one engine extension over atlas is `locations:` as a block sequence of maps,
  shipped behind a green round-trip gate (`test/roundtrip_test.py`).

## Install

`bin/init [target-dir]` reads `rasa.json` and applies each `element.files[]` /
`seed.files[]` entry by policy. Installs the spine + template + skills (incl. the
importer) into `.claude/`, seeds the collection seam + dashboard + lockfile.

## See also

- `content/library-rules.md` — the installed spine.
- `content/BUILD_PLAN.md` — the full spec + design record.
- `../module-atlas/` — the catalog chassis this forks; a site cites `lib`/`src` ids.
- `../module-research/` — a finding cites `[S1]`, which bridges to `lib`.
- `../domain-proverbs/` — owns `src-NNNN` + reliability; points `src.locator` at `lib`.
