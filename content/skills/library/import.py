#!/usr/bin/env python3
"""
rasa.module.library — importer.  Drive export (JSONL / CSV)  ->  library/docs/<block>/lib-NNNNNN.md

Usage:
    python3 import.py <library_root> <library_canon.md> <export_file> [<export_file> ...]

ZERO network. Consumes a LOCAL Drive export the user produced on their machine:
  - drive-export.jsonl   (first-class):  rclone lsjson --hash --recursive "gdrive:Library" | jq -c '.[]' > drive-export.jsonl
  - drive-export.csv     (fallback):     an Apps-Script / Sheet dump

Metadata-only at v0.1 (title/author/year parsed from filename + export; no byte read).
Dedup: L1 md5 (exact file) -> L2 ISBN/DOI (same work) -> L3 fuzzy work_key (FLAGGED, never
auto-merged). Idempotent: a re-import that changes nothing rewrites nothing (never renumbers).
Stages files; the human commits.
"""

import csv
import difflib
import json
import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

GOOGLE_NATIVE = "application/vnd.google-apps"
FMT_TYPE = {"epub": "book", "mobi": "book", "azw3": "book",
            "csv": "dataset", "tsv": "dataset", "xlsx": "dataset", "json": "dataset"}


def _norm_row(row):
    """Normalize an rclone-lsjson object OR a CSV row to a common file-record dict."""
    g = {(k or "").lower(): v for k, v in row.items()}   # CSV restkey is None
    hashes = row.get("Hashes") or row.get("hashes") or {}
    md5 = (hashes.get("md5") if isinstance(hashes, dict) else "") or \
        g.get("md5") or g.get("md5checksum") or ""
    mapped = {"id", "name", "size", "mimetype", "modtime", "path", "hashes",
              "md5", "md5checksum", "trashed"}
    extended = {k: v for k, v in g.items()
                if k not in mapped and v not in (None, "", [])}
    return {
        "file_id": str(g.get("id") or "").strip(),
        "name": str(g.get("name") or g.get("path") or "").strip().split("/")[-1],
        "path": str(g.get("path") or "").strip(),
        "size": str(g.get("size") or "").strip(),
        "mime": str(g.get("mimetype") or "").strip(),
        "md5": str(md5 or "").strip().lower(),
        "trashed": str(g.get("trashed") or "").strip().lower() in ("true", "1", "yes"),
        "extended": {k: str(v) for k, v in extended.items()},
    }


def read_jsonl(path):
    """-> (rows, bad). One malformed line is reported and skipped, never fatal."""
    rows, bad = [], []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                for o in (obj if isinstance(obj, list) else [obj]):
                    if isinstance(o, dict):
                        rows.append(_norm_row(o))
                    else:
                        bad.append((f"line {n}", "not a JSON object"))
            except (json.JSONDecodeError, AttributeError, TypeError) as e:
                bad.append((f"line {n}", f"parse error: {e}"))
    return rows, bad


def read_csv(path):
    """-> (rows, bad). One malformed row is reported and skipped, never fatal."""
    rows, bad = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, row in enumerate(csv.DictReader(f), 1):
            try:
                rows.append(_norm_row(row))
            except (AttributeError, TypeError, ValueError) as e:
                bad.append((f"row {n}", f"parse error: {e}"))
    return rows, bad


def parse_filename(name):
    """'Kuhn - Structure of Scientific Revolutions (1962).pdf' -> title/authors/year/format."""
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    fmt = ext.lower()
    year = ""
    m = re.search(r"\(?((?:1[5-9]|20)\d{2})\)?", stem)
    if m:
        year = m.group(1)
        stem = (stem[:m.start()] + stem[m.end():])
    stem = re.sub(r"\s+", " ", stem.replace("_", " ")).strip(" -")
    authors, title = [], stem
    if " - " in stem:
        left, _, right = stem.partition(" - ")
        if len(left) <= 60 and right:
            authors, title = [left.strip()], right.strip()
    return {"title": title or name, "authors": authors, "year": year, "format": fmt}


def type_of(fmt, mime):
    if fmt in FMT_TYPE:
        return FMT_TYPE[fmt]
    return "other"


def file_record(row, store_tmpl):
    """A row that survives the skip filters -> a parsed file record (with a tentative work)."""
    pf = parse_filename(row["name"])
    isbn = lib.normalize_isbn(next((v for k, v in row["extended"].items()
                                    if "isbn" in k.lower()), ""))
    doi = next((v for k, v in row["extended"].items() if k.lower() == "doi"), "")
    wk = lib.work_key(pf["title"], pf["authors"])
    loc = {"store": "gdrive", "file_id": row["file_id"]}
    if row["file_id"]:
        try:
            loc["url"] = store_tmpl.format(file_id=row["file_id"], path=row["path"])
        except (KeyError, IndexError):
            loc["url"] = f"https://drive.google.com/file/d/{row['file_id']}/view"
    loc["filename"] = row["name"]
    loc["format"] = pf["format"]
    if row["md5"]:
        loc["md5"] = row["md5"]
    if row["size"]:
        loc["size"] = row["size"]
    loc["primary"] = "true"
    ext = dict(row["extended"])
    if row["path"]:
        ext["loc_path"] = row["path"].rsplit("/", 1)[0] if "/" in row["path"] else row["path"]
    return {"pf": pf, "isbn": isbn, "doi": doi, "work_key": wk, "type": type_of(pf["format"], row["mime"]),
            "location": loc, "extended": ext}


def signature(fr):
    """The AUTO-MERGE key. Only strong signals auto-merge distinct files into one
    work: an ISBN, a DOI, or a work_key CORROBORATED by author + year. A bare or
    author-less work_key is too weak (many works share a title; an author-less
    filename yields a title-only key), so it gets a UNIQUE signature and never
    auto-merges — same-title collisions are FLAGGED for a human instead. Same bytes
    (md5) still cluster, handled separately in the union pass."""
    if fr["isbn"]:
        return "isbn:" + fr["isbn"]
    if fr["doi"]:
        return "doi:" + fr["doi"].lower()
    surname = fr["work_key"].split("|", 1)[0]
    year = fr["pf"].get("year", "")
    if surname and year:
        return "wk:" + fr["work_key"] + "|" + year
    return "uniq:" + (fr["location"].get("file_id") or fr["work_key"])


def build_entry(sid, group, source_file, source_type):
    head = group[0]
    pf = head["pf"]
    locations, seen = [], set()
    for fr in group:                      # a copy = a distinct file_id (matches merge_locations);
        loc = fr["location"]              # two identical-bytes files stay two resolvable locations
        key = loc.get("file_id") or loc.get("md5")
        if key and key in seen:
            continue
        seen.add(key)
        locations.append(loc)
    for i, loc in enumerate(locations):
        loc["primary"] = "true" if i == 0 else "false"
    ext = {}
    for fr in group:
        ext.update(fr["extended"])
    return {
        "id": sid, "title": pf["title"], "subtitle": "", "type": head["type"],
        "authors": pf["authors"], "editors": [], "year": pf["year"], "language": "",
        "isbn": head["isbn"], "doi": head["doi"], "url": "",
        "collection": "unfiled", "status": "stub", "tags": [], "related": [],
        "work_key": head["work_key"],
        "added": _now(),
        "locations": locations,
        "provenance": {"source_file": os.path.basename(source_file),
                       "source_type": source_type, "imported_at": _now_ts()},
        "field_source": {"title": "filename", "authors": "filename", "year": "filename"},
        "extended": ext,
    }


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _now_ts():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _stable(fm):
    # export-derived fields only: a re-import that changes none of these is a no-op.
    # `provenance` (timestamp) and `_body` (the reader's authored notes) are excluded.
    return {k: v for k, v in fm.items() if k not in ("provenance", "notes", "_body")}


def merge_locations(existing, incoming):
    """Update-or-append incoming copies by file_id; never drop a known copy."""
    out = [dict(l) for l in (existing or [])]
    by_fid = {l.get("file_id"): i for i, l in enumerate(out) if l.get("file_id")}
    for loc in incoming:
        fid = loc.get("file_id")
        if fid and fid in by_fid:
            out[by_fid[fid]] = dict(loc)
        else:
            out.append(dict(loc))
    for i, loc in enumerate(out):
        loc["primary"] = "true" if i == 0 else "false"
    return out


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    root, canon, inputs = argv[0], argv[1], argv[2:]
    collections = lib.load_collections(canon)
    try:
        thresh = float(lib.load_setting(canon, "title_similarity", "0.90") or "0.90")
    except ValueError:
        thresh = 0.90
    store_tmpl = lib.load_setting(canon, "gdrive", None) \
        or "https://drive.google.com/file/d/{file_id}/view"

    # existing entries + lookup indexes for idempotent re-join. NOTE: work_key is
    # deliberately NOT a re-join key — same files re-appear (matched by md5/file_id)
    # and strong ids (isbn/doi) re-join; a bare work_key is too weak to fold into an
    # existing entry (it would merge distinct same-title works).
    existing = {}
    by_md5, by_fid, by_isbn, by_doi = {}, {}, {}, {}
    docs_glob = os.path.join(root, "docs", "*", "lib-*.md")
    import glob
    for p in sorted(glob.glob(docs_glob)):
        try:
            fm = lib.parse_doc(p)
        except (ValueError, OSError):
            continue
        existing[fm["id"]] = fm
        for loc in fm.get("locations") or []:
            if loc.get("md5"):
                by_md5[loc["md5"]] = fm["id"]
            if loc.get("file_id"):
                by_fid[loc["file_id"]] = fm["id"]
        if fm.get("isbn"):
            by_isbn[fm["isbn"]] = fm["id"]
        if fm.get("doi"):
            by_doi[fm["doi"].lower()] = fm["id"]
    next_id = lib.highest_id(root) + 1

    minted = updated = unchanged = 0
    skipped, staged_cols, dup_pairs = [], {}, []

    for inp in inputs:
        low = inp.lower()
        try:
            if low.endswith((".jsonl", ".ndjson")):
                rows, bad = read_jsonl(inp)
                stype = "rclone-lsjson"
            elif low.endswith(".csv"):
                rows, bad = read_csv(inp)
                stype = "drive-csv"
            else:
                print(f"  ! skipping unsupported input: {inp} (need .jsonl or .csv)")
                continue
        except Exception as e:                                     # noqa: BLE001 — one bad file, not the batch
            print(f"  ! failed to read {inp}: {e} — skipped")
            continue
        for nm, why in bad:
            skipped.append((os.path.basename(inp), nm, why))

        # rows -> file records (with skip filters)
        frs = []
        for row in rows:
            if not row["file_id"]:
                skipped.append((os.path.basename(inp), row["name"] or "(no id)", "no file id"))
                continue
            if row["trashed"]:
                skipped.append((os.path.basename(inp), row["name"], "trashed"))
                continue
            if row["mime"].startswith(GOOGLE_NATIVE):
                skipped.append((os.path.basename(inp), row["name"], "google-native (export to a real file first)"))
                continue
            try:
                frs.append(file_record(row, store_tmpl))
            except Exception as e:                                 # noqa: BLE001
                skipped.append((os.path.basename(inp), row["name"], f"parse error: {e}"))

        # cluster into works: union rows sharing an md5 (same bytes) OR a strong
        # work-signature (isbn/doi/corroborated work_key). A weak/author-less work_key
        # gets a unique signature (see signature()) so distinct same-title works are
        # NEVER auto-merged — they are flagged below instead.
        parent = list(range(len(frs)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[ra] = rb

        md5_first, sig_first = {}, {}
        for idx, fr in enumerate(frs):
            m = fr["location"].get("md5")
            if m:
                union(idx, md5_first.setdefault(m, idx))
            s = signature(fr)
            union(idx, sig_first.setdefault(s, idx))
        groups_by_root = {}
        for idx in range(len(frs)):
            groups_by_root.setdefault(find(idx), []).append(frs[idx])
        groups = list(groups_by_root.values())

        # Fuzzy / exact-title near-dup across DISTINCT groups (flag, never merge).
        # Compares the folded-title part of each group's work_key, so an EXACT
        # author-less title collision (deliberately not auto-merged above) is
        # surfaced for a human, as well as genuinely fuzzy matches.
        reps = [g[0]["work_key"] for g in groups if g[0]["work_key"].strip("|")]
        for i in range(len(reps)):
            for j in range(i + 1, len(reps)):
                ta, tb = reps[i].split("|", 1)[-1], reps[j].split("|", 1)[-1]
                if ta and tb and difflib.SequenceMatcher(None, ta, tb).ratio() >= thresh:
                    dup_pairs.append((reps[i], reps[j]))

        for group in groups:
            entry = build_entry("PENDING", group, inp, stype)
            # match to an existing entry (idempotent re-join)
            match = None
            for loc in entry["locations"]:
                match = match or by_md5.get(loc.get("md5", "\0")) or by_fid.get(loc.get("file_id", "\0"))
            match = match or (entry["isbn"] and by_isbn.get(entry["isbn"])) \
                or (entry["doi"] and by_doi.get(entry["doi"].lower()))

            if match:
                old = existing[match]
                merged = dict(old)
                merged["locations"] = merge_locations(old.get("locations"), entry["locations"])
                merged["extended"] = {**old.get("extended", {}), **entry["extended"]}
                if _stable(merged) == _stable(old):
                    unchanged += 1
                    continue
                merged["provenance"] = {**old.get("provenance", {}), **entry["provenance"]}
                dst = os.path.join(root, lib.doc_relpath(lib.id_num(match)))
                open(dst, "w", encoding="utf-8").write(lib.render_doc(merged))
                existing[match] = merged
                updated += 1
            else:
                sid = lib.make_id(next_id)
                next_id += 1
                entry["id"] = sid
                if entry["collection"] not in collections and "unfiled" not in collections:
                    staged_cols[entry["collection"]] = staged_cols.get(entry["collection"], 0) + 1
                dst = os.path.join(root, lib.doc_relpath(lib.id_num(sid)))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, "w", encoding="utf-8").write(lib.render_doc(entry))
                existing[sid] = entry
                for loc in entry["locations"]:
                    if loc.get("md5"):
                        by_md5[loc["md5"]] = sid
                    if loc.get("file_id"):
                        by_fid[loc["file_id"]] = sid
                if entry["isbn"]:
                    by_isbn[entry["isbn"]] = sid
                if entry["doi"]:
                    by_doi[entry["doi"].lower()] = sid
                minted += 1

    print(f"✓ library import: {minted} new · {updated} updated · {unchanged} unchanged "
          f"(staged in {root}/docs/, not committed)")
    if dup_pairs:
        print(f"\n  ⚠ {len(dup_pairs)} possible duplicate work(s) (fuzzy title match) — "
              f"review, never auto-merged:")
        for a, b in dup_pairs[:20]:
            print(f"      {a}  ~  {b}")
        if len(dup_pairs) > 20:
            print(f"      … +{len(dup_pairs) - 20} more (see /library dedup)")
    if staged_cols:
        print("\n  ⚠ collections to declare in .claude/library-canon.md before /library export:")
        for c, n in sorted(staged_cols.items()):
            print(f"      {c}  ({n})")
    if skipped:
        print(f"\n  ⚠ {len(skipped)} row(s) skipped:")
        for src, nm, why in skipped[:20]:
            print(f"      {nm}  [{why}]")
        if len(skipped) > 20:
            print(f"      … +{len(skipped) - 20} more")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
