# Library Rules

The portable document-catalog discipline that `rasa.module.library` installs at
`.claude/library-rules.md`. It covers the one thing the module exists to do —
**catalog held documents** and **mint the `lib-NNNNNN` ids the rest of the corpus
cites** — plus the Drive-export ingest, dedup, the citation contract, and the
`lib`↔`src` boundary. **Read this file when importing a Drive export, adding a
document, citing one, or wiring a source to a document.**

This file is **Element-owned** — it refreshes on upgrade. It deliberately does
**not** decide the one thing that varies per project:

- **The `collection` taxonomy** (which shelves exist).

That lives in the project-owned **`.claude/library-canon.md`** (the library
analogue of atlas's `category→color` seam). This file references the seam; it
hardcodes none of it. **`/library index` and `/library export` hard-stop** if a
document uses a `collection` not declared in the seam. Inventing a collection is
the one inference this module refuses to make.

---

## The one idea, first: the library mints ids; it carries no judgment and no bytes

The library owns **document identity**. It holds **no reliability** (that is a
source property, the proverbs domain's `src`), **no confidence** (that is a claim
property, `module.research`'s finding), and **no bytes** (it points at Drive; it
copies nothing). Its whole job is to give every held work one **stable, resolvable
`lib-NNNNNN`** that a site, a finding, or a theory can cite — and to keep that id
stable even when the underlying file is moved, re-uploaded, or reformatted.

---

## The model in one screen

A **document** is a *work* the corpus holds (a book, paper, dataset, scan). It is a
light catalog record — the second consumer of the atlas catalog chassis, with one
addition (a work has more than one *copy*). The module gives each work **one file**,
keeps them **sharded by id**, ingests them from a **Drive export**, and mints the
**id everything else cites**.

```
   THE DOCUMENT NODE (a work, its copies)     THE CITATION STACK (everything cites DOWN)
   ─────────────────────────────────────      ─────────────────────────────────────────
   library/docs/<id-block>/                    finding (F3)   ← claims cite here, only here
     lib-004217.md                                │ cites
       frontmatter: the WORK                     [S1] sources.md      (module.research owns)
         (title, authors, year, isbn, …)          │ Global: src-0012
       locations: the COPIES (a block)           src-0012            (proverbs owns; reliability)
         - store/file_id/url/format/md5            │ locator: lib-004217
   library/INDEX.md   (dashboard)               lib-004217          (THIS module mints; bytes-pointer)
   library/catalog.jsonl · bibliography.md  ← the real rollup (CSL-JSON, generated)
```

---

## What a document is — the file-per-work node

A document is **one markdown file per *work***: `library/docs/<id-block>/lib-NNNNNN.md`.
FRBR collapsed to two levels — the **work** in frontmatter, its **copies** in a
`locations:` block. Frontmatter is the greppable layer; the body holds reading
notes a spreadsheet cell can't. Sharded classification-free on the id (blocks of
1000); at 5,000 docs that is 5 shard directories — git-diffable, ripgrep-fast.

**`collection` is a frontmatter field, never a folder.** Re-shelving a work is a
one-line edit, not a file move that would break every `lib-NNNNNN` reference.

### The `lib-NNNNNN` id

- **Decoupled from the Drive `file_id`.** The file can be re-uploaded (new
  `file_id`), moved, or format-swapped; `lib-004217` still means the same work.
  This is the whole reason the id exists.
- **Zero-padded to a fixed 6 digits** (1M headroom), **fixed once** — widening
  would rename every file and every reference. `highest + 1`, never recycled,
  immutable, filename == id.
- References point at the **id** (`rg lib-004217` is the backlink index), never at
  the mutable title or the volatile `file_id`.

### Frontmatter

```yaml
---
id: lib-004217                 # [M] minted, stable, never reused — THE citation anchor
title: "Structure of Scientific Revolutions"
type: book                     # [M] book|chapter|paper|article|report|dataset|web|scan|manuscript|other
authors: ["Kuhn, Thomas S."]   # [M] flow list, "Family, Given"
year: 1962
isbn: "9780226458120"          # [M] normalized ISBN-13 — the dedup superpower
doi: ""
collection: philosophy         # [D-facet] project-owned controlled shelf — the seam + hard-stop
status: cataloged              # [M] stub | cataloged | needs-review | duplicate-candidate | retired
tags: [paradigms]              # [M] flat reused substrate layer
related: []                    # [M] intra-library links (chapter→book, edition→edition)
work_key: "kuhn|structureofscientificrevolutions"   # [M] dedup fingerprint (derived, stored once)
added: 2026-07-18
locations:                     # [M] BLOCK SEQUENCE — the copies; ≥1 item
  - store: gdrive
    file_id: "1A2b3C4d5E"
    url: "https://drive.google.com/file/d/1A2b3C4d5E/view"
    format: pdf
    md5: "d41d8cd98f00b204e9800998ecf8427e"
    size: 4821223
    primary: true
provenance: { source_file: drive-export.jsonl, source_type: rclone-lsjson, imported_at: … }
field_source: { title: filename, authors: filename, year: filename }   # [M] what Stage-B may safely fill
extended: {}                   # [M] every unmapped export column, verbatim
---
```

`collection` is the project-owned facet; everything else is module-owned. `status:
stub` is the honest resting state of a metadata-only-from-filename entry.

## The Drive-export ingest

**Zero network.** The sandbox cannot reach Drive; the importer
(`.claude/skills/library/import.py`) consumes a **local export you produce on your
machine**, as a pure `rows → entries` transform:

- **`drive-export.jsonl` (first-class)** — `rclone lsjson --hash --recursive
  "gdrive:Library" | jq -c '.[]' > drive-export.jsonl`. Carries `md5` → exact dedup.
- **`drive-export.csv` (fallback)** — a Sheet / Apps-Script dump; thinner, may lack
  hashes. Unmapped columns → `extended`, never dropped.

**Skips (reported, never fatal):** a Google-native doc (`vnd.google-apps.*` — export
it to a real file first), a trashed file, a row with no file id. One malformed row
is reported and skipped; one bad file never aborts the batch.

**Metadata-only at v0.1.** Title/author/year are parsed from the filename + export;
no byte is read. A **Stage-B pass (v0.2)** — text/embedded-metadata extraction and
ISBN→OpenLibrary / DOI→Crossref enrichment — runs where the bytes are readable
(your machine, not the sandbox), is provenance-tagged via `field_source`, and
**never clobbers a `manual` field**.

## Dedup — cluster, never auto-merge across works

- **L1 — exact file (`md5`).** Two rows with the same bytes are the same file → one
  copy (deduped).
- **L2 — same work, different copies (ISBN/DOI).** Merged into one work with **N
  locations**.
- **L3 — corroborated `work_key`.** A `work_key` (`surname|foldedtitle`) auto-merges
  only when it is **corroborated by author + year** (`surname` present *and* a year
  parsed) → one work, N locations. A bare or **author-less** `work_key` (a
  title-only key — common in a filename dump) is too weak to auto-merge and is
  **flagged**, not merged (two different works often share a title).
- **Fuzzy or exact title match across works not auto-merged** (title similarity ≥
  the seam `title_similarity` threshold) → **flagged** as a `duplicate-candidate` in
  the report, **never auto-merged.** A human confirms.

The `work_key` is a derived fingerprint (`surname|foldedtitle`), stored once. Same
bytes (`md5`) always cluster regardless of the name.

## Idempotent re-ingest — the citation-stability contract

Re-running the importer on a Drive export **matches** each work to an existing entry
by `md5 → file_id → ISBN/DOI` (a bare `work_key` is too weak to re-join), **merges
locations in place** (update by
`file_id`, append new; never drop a known copy), and **mints only for genuinely new
works**. A re-import that changes nothing **rewrites nothing** and **never
renumbers** — so a `lib-NNNNNN` printed in a citation last year still resolves. A
merge preserves every authored field (the whole biblio record, `collection`,
`status`, `tags`, and any `[D]` overlay); only `locations`/`provenance`/`extended`
come from the export.

## The citation contract

One stable, greppable, resolvable token per work — **freeze it once**:

1. **`lib-NNNNNN`** — in frontmatter and filename; `rg lib-NNNNNN` is the backlink
   index. Decoupled from `file_id`, never reused.
2. **Inline biblio** — `title`/`authors`/`year` render a citation without opening the
   file.
3. **Resolvable location** — `id → entry → locations[primary].url`. A moved file
   appends a location; old citations resolve through the id.
4. **Locator grammar (a frozen public contract):** `lib-004217` (work) · `#p137`
   (page) · `#ch4` / `#sec2.3` · `#loc880` (epub) · `#%42` (percent, unpaginated).
5. **Integrity** — a location's `md5`/`checksum_sha256` lets a citation be *verified*
   to still point at the same bytes.

## The `lib` ↔ `src` boundary — two registries, bridged

`lib-NNNNNN` (a held document) and `src-NNNN` (an evidence source, in the proverbs
domain) are **two registries joined by one directional field**, not the same
registry and not a subset:

- **Everything cites down.** An **atlas site** cites a `lib`/`src` id in its
  `sources:`. A **research finding** cites its topic's local `[S1]` shelf **only**;
  the shelf bridges out via `Global: src-NNNN` (present) or `Locator: lib-NNNNNN`
  (domain absent). A **theory** resolves transitively through a finding — its schema
  never names a `lib` id.
- **`src` → `lib` is the bridge.** When a proverbs `src` record's source *is* a held
  document, it points its existing `locator:` at a `lib` id — **no new field on
  `src`, no re-mint.** The join is **strictly one-directional**; "who cites
  `lib-004217`" is answered by `rg`, the citer's job — there is **no `sources:`
  back-pointer on the lib node** (a second join direction is the two-overlapping-
  registries failure in miniature).
- **Reliability reaches a document only down the stack** (`finding → [S1] → src-0012
  (reliability: high) → lib-004217`). The library invents no third trust axis,
  preserving the domain's `reliability ≠ confidence` invariant. Two artifacts of one
  real-world evidence get two ids cleanly: an interview is `src kind:
  personal-communication`; its Drive transcript is a `lib` entry the interview's
  `src.locator` points at.

**Graceful degradation** — every floor is droppable and `requires.elements[]` stays
empty:

| Drop | What happens | Valid? |
|---|---|---|
| **the library** | `lib-…` tokens become opaque refs; `src` still holds title/author/excerpt, so every claim stays defensible — only resolve-to-bytes is lost | Yes |
| **the proverbs domain** | the `src` registry vanishes; findings still cite `[S1]`; the shelf's `Locator:` points straight at `lib-NNNNNN` | Yes |
| **module.research** | topics vanish; the library is a valid standalone catalog | Yes |

## The INDEX — a dashboard, not a table

`library/INDEX.md` is **not** a per-document table. It leads with counts + a
`collection` facet table + a health block (staged/undeclared collections,
duplicate-candidates pending, locations missing a checksum, held-but-uncited). The
generated `library/catalog.jsonl` (CSL-JSON) and `bibliography.md` are the real
at-a-glance rollup — a bibliography is a projection of the catalog, never a rewrite.

## Conventions (mandatory)

- **Ids are identity.** `lib-NNNNNN`, immutable, fixed 6 digits, never recycled.
  Re-shelving edits `collection:`; the id never moves.
- **The library holds no bytes, no reliability, no confidence.** It points at Drive
  and mints ids. Trust and quality are the `src`/finding layers' job.
- **`collection` is a field, never a folder.** Sharding is on the id only.
- **Cite down, never up.** No `sources:` back-pointer on a lib node; `src.locator`
  bridges `src → lib`, one direction.
- **No column dropped.** Every unmapped export field lands in `extended`.
- **Never invent a collection.** `index`/`export` hard-stop on an undeclared one.
- **Never delete a work — retire it.** `status: retired`; the id is kept, never
  reused. A retired work's copies stay listed.
- **Dedup clusters; it never auto-merges across works.** Fuzzy matches are flagged
  for a human.
- **Idempotent, stage-never-commit.** Re-import never renumbers; the human commits.

## Soft cross-references to sibling modules (degrade gracefully)

Present-if-mounted; never hardened into `requires.elements[]`:

- **`rasa.module.atlas`** — a site cites a `lib`/`src` id in its `sources:`.
- **`rasa.module.research`** — a finding cites `[S1]`; the shelf bridges to `lib` when
  the proverbs `src` layer is absent.
- **`rasa.domain.proverbs`** — owns `src-NNNN` + reliability + the redistribution rule
  for committed excerpts; points `src.locator` at `lib` ids.
- A future **`module.catalog`** (the extracted base) is a *future consideration only* —
  this module is self-contained; `requires.elements[]` stays empty until a kernel
  dependency-resolver exists.
