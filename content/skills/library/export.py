#!/usr/bin/env python3
"""
rasa.module.library — exporter.  library/docs/**/lib-*.md  ->  catalog.jsonl (CSL-JSON) + bibliography.md

Usage:
    python3 export.py <library_root> <library_canon.md> [csl|bibtex|both]

- HARD-STOP: refuses to project any document whose `collection` is not declared in
  the seam (the one inference the module won't make). Declare it first.
- The generated catalog.jsonl (CSL-JSON) is the real at-a-glance rollup; a
  bibliography is a projection of it, never a rewrite.

Standard library only.
"""

import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lib  # noqa: E402

CSL_TYPE = {"book": "book", "chapter": "chapter", "paper": "article-journal",
            "article": "article-journal", "report": "report", "dataset": "dataset",
            "web": "webpage", "manuscript": "manuscript", "scan": "book"}


def load_docs(root):
    return [lib.parse_doc(p) for p in
            sorted(glob.glob(os.path.join(root, "docs", "*", "lib-*.md")))]


def _authors_csl(authors):
    out = []
    for a in authors or []:
        if "," in a:
            fam, giv = a.split(",", 1)
            out.append({"family": fam.strip(), "given": giv.strip()})
        else:
            out.append({"family": a.strip()})
    return out


def _primary_url(fm):
    for loc in fm.get("locations") or []:
        if str(loc.get("primary")).lower() == "true":
            return loc.get("url", "")
    locs = fm.get("locations") or []
    return locs[0].get("url", "") if locs else ""


def to_csl(fm):
    item = {"id": fm["id"], "type": CSL_TYPE.get(fm.get("type", ""), "document")}
    if fm.get("title"):
        item["title"] = fm["title"]
    if fm.get("authors"):
        item["author"] = _authors_csl(fm["authors"])
    if fm.get("editors"):
        item["editor"] = _authors_csl(fm["editors"])
    if fm.get("year"):
        item["issued"] = {"date-parts": [[int(fm["year"])]]} if str(fm["year"]).isdigit() \
            else {"literal": fm["year"]}
    for k, ck in (("publisher", "publisher"), ("edition", "edition"), ("isbn", "ISBN"),
                  ("doi", "DOI"), ("container_title", "container-title"),
                  ("volume", "volume"), ("issue", "issue"), ("pages", "page"),
                  ("language", "language")):
        if fm.get(k):
            item[ck] = fm[k]
    if fm.get("page_count"):
        item["number-of-pages"] = fm["page_count"]
    url = _primary_url(fm)
    if url:
        item["URL"] = url
    return item


def bib_line(fm):
    auth = "; ".join(fm.get("authors") or []) or "[no author]"
    yr = f" ({fm['year']})" if fm.get("year") else ""
    return f"- {auth}{yr}. *{fm.get('title', '')}*. `{fm['id']}`"


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    root, canon = argv[0], argv[1]
    which = argv[2] if len(argv) > 2 else "both"
    collections = lib.load_collections(canon)
    docs = load_docs(root)

    in_use = {d.get("collection", "") for d in docs if d.get("collection")}
    missing = sorted(c for c in in_use if c not in collections)
    if missing:
        print("✗ export refused — these in-use collections are not declared in the seam "
              f"({canon}):", file=sys.stderr)
        for c in missing:
            print(f"      {c}", file=sys.stderr)
        print("  Declare them in the `collections:` block first.", file=sys.stderr)
        return 1

    wrote = []
    if which in ("csl", "both"):
        p = os.path.join(root, "catalog.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            for d in docs:
                f.write(json.dumps(to_csl(d), ensure_ascii=False) + "\n")
        wrote.append(p)
        p2 = os.path.join(root, "bibliography.md")
        with open(p2, "w", encoding="utf-8") as f:
            f.write("# Bibliography\n\n*Generated from the library by `/library export`.*\n\n")
            for d in sorted(docs, key=lambda x: ((x.get("authors") or [""])[0].lower(),
                                                 str(x.get("year") or ""))):
                f.write(bib_line(d) + "\n")
        wrote.append(p2)
    if which in ("bibtex", "both"):
        p = os.path.join(root, "library.bib")
        with open(p, "w", encoding="utf-8") as f:
            for d in docs:
                f.write(_bibtex(d) + "\n")
        wrote.append(p)

    print(f"✓ exported {len(docs)} document(s):")
    for p in wrote:
        print(f"      {p}")
    return 0


def _bibtex(fm):
    kind = {"book": "book", "paper": "article", "article": "article",
            "report": "techreport", "chapter": "incollection"}.get(fm.get("type", ""), "misc")
    fields = []
    if fm.get("authors"):
        fields.append(("author", " and ".join(fm["authors"])))
    if fm.get("title"):
        fields.append(("title", fm["title"]))
    if fm.get("year"):
        fields.append(("year", fm["year"]))
    for k, bk in (("publisher", "publisher"), ("isbn", "isbn"), ("doi", "doi")):
        if fm.get(k):
            fields.append((bk, fm[k]))
    body = ",\n  ".join(f'{k} = {{{v}}}' for k, v in fields)
    return f"@{kind}{{{fm['id']},\n  {body}\n}}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
