---
name: library
description: Catalog a large document library and mint the lib-NNNNNN ids the corpus cites. Import a Google Drive export (rclone JSONL or CSV) into deduplicated document records, manage collections, and export a bibliography (CSL-JSON / BibTeX). Reads .claude/library-rules.md (the discipline) + .claude/library-canon.md (the collection facet). Triggered by "/library", "import my library", "index my documents", "catalog books", "drive export", "bibliography", "cite a document", "lib-", "dedup documents".
---

# /library — the document catalog driver

Manage `library/docs/<id-block>/lib-NNNNNN.md` — a catalog of held documents that
mints the stable `lib-NNNNNN` ids sites, findings, and theories cite. **Read
`.claude/library-rules.md` first** (the node, the id, the ingest, the dedup, the
`lib`↔`src` boundary). The `collection` facet is the project-owned
`.claude/library-canon.md` seam.

Ingest and dedup are **deterministic Python** in this folder, **zero network** —
call them; never hand-parse thousands of rows or invent metadata in prose. All
operations **stage** files; the human commits.

## Behavior contract

- Every work is one file with an immutable `lib-NNNNNN` id (fixed 6 digits, never
  recycled), decoupled from the volatile Drive `file_id`. `collection` is a field,
  never a folder; sharding is on the id.
- The library holds **no bytes, no reliability, no confidence** — it mints ids and
  points at Drive. Reliability lives on the proverbs `src` layer; confidence on a
  research finding.
- Ingest is metadata-only at v0.1, **stages** unknown collections and duplicate
  candidates (never halts a bulk load), and is **idempotent** — a re-import that
  changes nothing rewrites nothing and never renumbers.
- Export/index **hard-stop** on a `collection` not declared in the seam.
- Cite **down** (`src.locator → lib`); never add a `sources:` back-pointer to a lib
  node. Never auto-merge a fuzzy duplicate. Never delete a work — retire it.

## Process

Run the helpers from `.claude/skills/library/` (`<root>` = the library root, default
`library/`; `<canon>` = `.claude/library-canon.md`):

- **`/library import <export-file>`** — `python3 .claude/skills/library/import.py <root> <canon> <export...>`.
  Consumes a **local** Drive export (`rclone lsjson --hash … > drive-export.jsonl`,
  or a Sheet/CSV). Clusters copies into works (dedup md5 → ISBN/DOI → work_key),
  skips Google-native/trashed/id-less rows, flags fuzzy duplicates. Review the
  report, declare any staged collections, then stage the new/updated files.
- **`/library new "<title>" [type]`** — scaffold one work from
  `.claude/library-template/doc.md` (assign `highest+1` id, fill placeholders).
- **`/library dedup`** — re-run the fuzzy pass, refresh the duplicate-candidates
  report; a human confirms each (never auto-merged).
- **`/library index`** — regenerate `library/INDEX.md` (counts + collection facet +
  health block). **Hard-stops** on an undeclared collection.
- **`/library export [csl|bibtex|both]`** — `python3 .claude/skills/library/export.py <root> <canon> [both]`.
  Writes `library/catalog.jsonl` (CSL-JSON) + `bibliography.md` (+ `library.bib`).
  Hard-stops on an undeclared collection.
- **`/library cite lib-NNNNNN[#p137]`** — render an inline citation from the entry.
- **`/library resolve lib-NNNNNN`** — id → the primary location's Drive URL.
- **`/library link lib-NNNNNN src-NNNN`** — **render** the `locator: lib-NNNNNN`
  bridge line to add to the proverbs-owned `src-NNNN` record (the one directional
  join). The library proposes; the `src` layer is the single writer of `src.locator`
  — do not silently edit a domain-owned file (paths aren't hardcoded here).

## What NOT to do

- Don't hand-convert a Drive export or invent bibliographic metadata — call the
  importer; correct fields by hand afterward (mark `field_source: manual`).
- Don't assign a document a collection not in the seam (export will refuse).
- Don't put reliability/confidence on a lib node; don't copy bytes into the repo;
  don't add a `sources:` back-pointer.
- Don't auto-merge duplicates; don't recycle an id; don't renumber on re-import.
- Don't build text extraction / ISBN-DOI enrichment here at v0.1 — that is the
  additive Stage-B (v0.2) that runs where the bytes are readable.

## Done when

- Imported works are valid files under `library/docs/<block>/`, staged not
  committed; staged collections + duplicate-candidates reported.
- `library/catalog.jsonl` + `bibliography.md` regenerate cleanly (no undeclared
  collection), and a re-import of the same export is a no-op (idempotent).
- The human reviews and commits.
