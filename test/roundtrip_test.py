#!/usr/bin/env python3
"""
rasa.module.library — the release gate. Run before any tag:

    python3 test/roundtrip_test.py        # exit 0 = green

Covers:
  A. INGEST + DEDUP — corroborated (author+year) copies of one work cluster into
     one entry with two locations; two DISTINCT author-less same-title works are
     NEVER auto-merged, only flagged; google-native / trashed / id-less rows and a
     malformed line are skipped, not fatal.
  B. IDEMPOTENCY — re-importing the same export changes nothing, rewrites no file.
  C. MERGE / CURATION — a re-import preserves an authored collection + a corrected
     title, and preserves the reader's body notes even when a location changes.
  D. FM ENGINE — a multi-location block sequence round-trips, incl. a newline in a
     value.
  E. EXPORT — CSL-JSON + bibliography generate; export HARD-STOPS on an undeclared
     collection.
"""

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
LIBSK = os.path.join(HERE, "..", "content", "skills", "library")
sys.path.insert(0, LIBSK)
import lib  # noqa: E402

SEAM = "# Library Canon\n    collections:\n      - unfiled\n      - philosophy\n    title_similarity: 0.90\n"

_ROWS = [
    {"Path": "Lib/Kuhn - Structure of Scientific Revolutions (1962).pdf",
     "Name": "Kuhn - Structure of Scientific Revolutions (1962).pdf",
     "Size": 100, "MimeType": "application/pdf", "ID": "1A2b", "Hashes": {"md5": "aaa"}},
    {"Path": "Lib/backups/Kuhn - Structure of Scientific Revolutions (1962).pdf",
     "Name": "Kuhn - Structure of Scientific Revolutions (1962).pdf",
     "Size": 101, "MimeType": "application/pdf", "ID": "Z9", "Hashes": {"md5": "bbb"}},
    {"Path": "Lib/Popper - The Logic of Scientific Discovery (1959).epub",
     "Name": "Popper - The Logic of Scientific Discovery (1959).epub",
     "Size": 200, "MimeType": "application/epub+zip", "ID": "P1", "Hashes": {"md5": "ccc"}},
    {"Path": "Lib/Meditations.pdf", "Name": "Meditations.pdf",
     "Size": 300, "MimeType": "application/pdf", "ID": "M1", "Hashes": {"md5": "m1"}},
    {"Path": "Lib/misc/Meditations.epub", "Name": "Meditations.epub",
     "Size": 301, "MimeType": "application/epub+zip", "ID": "M2", "Hashes": {"md5": "m2"}},
    {"Name": "Notes.gdoc", "MimeType": "application/vnd.google-apps.document", "ID": "G1"},
    {"Name": "Trashed.pdf", "MimeType": "application/pdf", "ID": "T1", "Trashed": True},
    {"Name": "Orphan.pdf", "MimeType": "application/pdf"},
]
# ... plus two malformed trailing lines the importer must skip, not choke on.
EXPORT = "\n".join(json.dumps(o) for o in _ROWS) + "\n{ not valid json\n99\n"


def run(script, *args):
    r = subprocess.run([sys.executable, os.path.join(LIBSK, script), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def load(root):
    return {d["id"]: d for d in
            (lib.parse_doc(p) for p in sorted(glob.glob(os.path.join(root, "docs", "*", "lib-*.md"))))}


def snapshot(root):
    return {p: open(p, "rb").read()
            for p in sorted(glob.glob(os.path.join(root, "docs", "*", "lib-*.md")))}


def main():
    tmp = tempfile.mkdtemp(prefix="library-gate-")
    try:
        canon = os.path.join(tmp, "library-canon.md")
        open(canon, "w").write(SEAM)
        exp = os.path.join(tmp, "drive-export.jsonl")
        open(exp, "w").write(EXPORT)
        root = os.path.join(tmp, "library")

        # A) ingest + dedup
        rc, out = run("import.py", root, canon, exp)
        assert rc == 0, out
        docs = load(root)
        assert len(docs) == 4, f"expected 4 works (Kuhn+Popper+2 Meditations), got {len(docs)}:\n{out}"
        kuhn = next(d for d in docs.values() if "structure" in d["work_key"])
        assert len(kuhn["locations"]) == 2, f"corroborated copies should merge to 2 locations: {kuhn['locations']}"
        assert {l["file_id"] for l in kuhn["locations"]} == {"1A2b", "Z9"}
        meds = [d for d in docs.values() if d["work_key"] == "|meditations"]
        assert len(meds) == 2, f"author-less same-title works must NOT auto-merge, got {len(meds)}"
        assert "duplicate work" in out.lower(), "the two Meditations must be flagged as duplicate-candidates"
        assert "meditations" in out.lower()
        assert "not a json object" in out.lower() and "parse error" in out.lower(), "malformed lines not reported"
        assert "google-native" in out.lower() and "trashed" in out.lower() and "no file id" in out.lower()

        # B) idempotency — re-import changes nothing, rewrites nothing
        snap = snapshot(root)
        rc, out = run("import.py", root, canon, exp)
        assert rc == 0 and "0 new" in out and "unchanged" in out, f"not idempotent:\n{out}"
        assert snapshot(root) == snap, "idempotent re-import rewrote a file"

        # C) curation + body preservation across a real update
        kp = os.path.join(root, lib.doc_relpath(lib.id_num(kuhn["id"])))
        fm = lib.parse_doc(kp)
        fm["collection"] = "philosophy"
        fm["title"] = "Structure of Scientific Revolutions"    # corrected off the filename guess
        fm["status"] = "cataloged"
        fm["_body"] = fm["_body"].replace("## Notes\n", "## Notes\nMARGINAL NOTE ABC\n\n## My subhead\ntail\n")
        open(kp, "w").write(lib.render_doc(fm))
        # a second export where the Kuhn 1A2b copy changed size -> a real update
        exp2 = os.path.join(tmp, "drive-export-2.jsonl")
        rows2 = [dict(r, Size=150) if r.get("ID") == "1A2b" else r for r in _ROWS]
        open(exp2, "w").write("\n".join(json.dumps(o) for o in rows2))
        rc, out = run("import.py", root, canon, exp2)
        assert rc == 0, out
        m = lib.parse_doc(kp)
        assert m["collection"] == "philosophy", f"collection reverted: {m['collection']}"
        assert m["title"] == "Structure of Scientific Revolutions", f"title reverted: {m['title']}"
        assert "MARGINAL NOTE ABC" in m["_body"] and "tail" in m["_body"], "reader's body notes were wiped"
        assert any(l.get("size") == "150" for l in m["locations"]), "the changed location size did not update"
        assert len(m["locations"]) == 2, "locations lost on update"

        # D) FM engine round-trip, incl. a newline in a value
        e = {"id": "lib-000009", "title": "X: a \"study\", vol 2", "type": "book",
             "authors": ["Zed, Q."], "collection": "unfiled", "status": "stub",
             "tags": [], "related": [], "work_key": "zed|x", "added": "2026-07-18",
             "locations": [{"store": "gdrive", "file_id": "F1",
                            "filename": "line1\nline2.pdf", "format": "pdf",
                            "md5": "null", "primary": "true"},
                           {"store": "gdrive", "file_id": "F2", "primary": "false"}],
             "provenance": {}, "field_source": {}, "extended": {}, "cadence": "365d"}
        back = lib.parse_frontmatter(lib.emit_frontmatter(e))
        for k in ("id", "title", "authors", "locations", "cadence", "work_key"):
            assert back.get(k) == e.get(k), f"FM round-trip broke on {k}: {back.get(k)!r} != {e.get(k)!r}"
        assert back["locations"][0]["filename"] == "line1\nline2.pdf", "newline in a value not preserved"
        assert back["locations"][0]["md5"] == "null", "literal 'null' collapsed to None"

        # E) export: CSL + bib, then hard-stop on an undeclared collection
        rc, out = run("export.py", root, canon, "both")
        assert rc == 0, out
        csl = [json.loads(l) for l in open(os.path.join(root, "catalog.jsonl")) if l.strip()]
        assert len(csl) == 4 and any(c["type"] == "book" for c in csl), csl
        fm2 = lib.parse_doc(kp)
        fm2["collection"] = "mystery"
        open(kp, "w").write(lib.render_doc(fm2))
        rc, out = run("export.py", root, canon, "csl")
        assert rc == 1 and "mystery" in out, f"export did not hard-stop on undeclared collection:\n{out}"

        print("✓ library gate GREEN — corroborated-merge + author-less-no-merge + flag + skips/"
              "malformed-lines, idempotency, curation + body-notes preserved across an update, "
              "FM newline/multi-location round-trip, CSL export + collection hard-stop all hold.")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
