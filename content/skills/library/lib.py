#!/usr/bin/env python3
"""
rasa.module.library — shared converter library.

Deterministic helpers for the document node, dedup, and the frontmatter engine.
Standard library only. Forked from the module.atlas catalog engine and extended
with the one shape atlas did not need: `locations:` as a block SEQUENCE OF MAPS
(a work has ≥1 copy). The emitter and parser are inverses — the round-trip gate
(test/roundtrip_test.py) proves it, since a silently dropped/reordered location
would corrupt a citation's resolve-to-bytes.
"""

import os
import re
import unicodedata

# ---- id scheme -------------------------------------------------------------

ID_PREFIX = "lib-"
ID_WIDTH = 6           # catalog-family width, fixed once; widening renames every file
SHARD = 1000


def id_num(lib_id):
    return int(str(lib_id).split("-", 1)[1])


def make_id(n):
    return f"{ID_PREFIX}{int(n):0{ID_WIDTH}d}"


def id_block(n):
    lo = (int(n) // SHARD) * SHARD
    return f"{lo:0{ID_WIDTH}d}-{lo + SHARD - 1:0{ID_WIDTH}d}"


def doc_relpath(n):
    """42 -> 'docs/000000-000999/lib-000042.md' (relative to the library root)."""
    return os.path.join("docs", id_block(n), make_id(n) + ".md")


def highest_id(library_root):
    hi = -1
    docs = os.path.join(library_root, "docs")
    if not os.path.isdir(docs):
        return hi
    for block in os.listdir(docs):
        bdir = os.path.join(docs, block)
        if not os.path.isdir(bdir):
            continue
        for fn in os.listdir(bdir):
            m = re.match(r"^(lib-\d+)\.md$", fn)
            if m:
                hi = max(hi, id_num(m.group(1)))
    return hi


# ---- dedup helpers ---------------------------------------------------------

_ARTICLES = ("the ", "a ", "an ")


def normalize_isbn(s):
    """Strip to digits/X; return '' if not a plausible ISBN-10/13."""
    d = re.sub(r"[^0-9Xx]", "", str(s or "")).upper()
    return d if len(d) in (10, 13) else ""


def _fold(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "", s.lower())


def work_key(title, authors):
    """A dedup fingerprint: 'surname|foldedtitle'. Derived, stored once."""
    t = str(title or "").strip().lower()
    for art in _ARTICLES:
        if t.startswith(art):
            t = t[len(art):]
            break
    surname = ""
    if authors:
        first = authors[0] if isinstance(authors, list) else authors
        surname = _fold(str(first).split(",")[0])
    return f"{surname}|{_fold(t)}"


# ---- frontmatter engine ----------------------------------------------------
# Fork of atlas's engine + a block sequence-of-maps for `locations`.

FM_ORDER = [
    "id", "title", "subtitle", "type", "authors", "editors", "year", "language",
    "publisher", "edition", "page_count", "container_title", "volume", "issue",
    "pages", "isbn", "doi", "url", "collection", "status", "tags", "related",
    "work_key", "added", "locations", "provenance", "field_source", "extended",
]
NESTED = ("provenance", "field_source", "extended")
LISTS = ("authors", "editors", "tags", "related")
LISTMAPS = ("locations",)
LOC_ORDER = ["store", "file_id", "url", "filename", "format", "md5",
             "checksum_sha256", "size", "primary"]

# Fields a re-ingest is authoritative for (the Drive export carries them);
# everything else on an existing entry — the whole biblio record, `collection`,
# `status`, `tags`, `related`, `work_key`, `field_source`, and any [D] overlay —
# is authored/curated and PRESERVED on merge, so a re-import never clobbers a
# corrected title or a shelving decision. See import.merge_entry.
SOURCE_FIELDS = {"locations", "provenance", "extended"}

_SAFE = re.compile(r"^[A-Za-z0-9_./:+@-]+$")


def _esc(s):
    return (s.replace("\\", "\\\\").replace('"', '\\"')
             .replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t"))


def _unesc(s):
    out, i = [], 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            out.append({"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\"}
                       .get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _emit_scalar(v):
    if v is None:
        return "null"
    s = str(v)
    # Force-quote the empty string, the reserved token "null", and anything with a
    # char outside _SAFE (spaces, punctuation, newlines/tabs) so it survives a
    # round-trip on ONE line — a raw newline would split a value across lines and
    # drop the following key.
    if s == "" or s == "null" or not _SAFE.match(s):
        return '"' + _esc(s) + '"'
    return s


def _parse_scalar(s):
    s = s.strip()
    if s == "":
        return ""
    if s == "null":
        return None
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        return _unesc(s[1:-1])
    return s


def _emit_list(items):
    return "[" + ", ".join(_emit_scalar(x) for x in (items or [])) + "]"


def _parse_list(s):
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1].strip()
    if not s:
        return []
    out, cur, q = [], "", False
    for ch in s:
        if ch == '"':
            q = not q
            cur += ch
        elif ch == "," and not q:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return [_parse_scalar(x) for x in out]


def _emit_locations(locs):
    lines = ["locations:"]
    for loc in (locs or []):
        keys = [k for k in LOC_ORDER if k in loc] + [k for k in loc if k not in LOC_ORDER]
        if not keys:
            lines.append("  - {}")
            continue
        for i, k in enumerate(keys):
            prefix = "  - " if i == 0 else "    "
            lines.append(f"{prefix}{k}: {_emit_scalar(loc[k])}")
    return lines


def emit_frontmatter(d):
    lines = []
    def emit_key(k, v):
        if k in NESTED:
            lines.append(f"{k}:")
            for sk in (v or {}):
                lines.append(f"  {sk}: {_emit_scalar(v[sk])}")
        elif k in LISTMAPS:
            lines.extend(_emit_locations(v))
        elif k in LISTS:
            lines.append(f"{k}: {_emit_list(v)}")
        else:
            lines.append(f"{k}: {_emit_scalar(v)}")
    for k in FM_ORDER:
        if k in d:
            emit_key(k, d[k])
    for k in d:                       # preserve unknown / [D] keys verbatim
        if k not in FM_ORDER:
            emit_key(k, d[k])
    return "\n".join(lines)


def parse_frontmatter(text):
    d = {}
    mode = None          # None | ("nested", key) | ("locs", key)
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.startswith("  ") and mode is not None:
            stripped = raw.strip()
            kind, key = mode
            if kind == "locs":
                if stripped == "{}":
                    d[key].append({})
                elif stripped.startswith("- "):
                    item = {}
                    d[key].append(item)
                    rest = stripped[2:].strip()
                    if rest and rest != "{}":
                        k, _, v = rest.partition(":")
                        item[k.strip()] = _parse_scalar(v)
                else:
                    if d[key]:
                        k, _, v = stripped.partition(":")
                        d[key][-1][k.strip()] = _parse_scalar(v)
            else:  # nested map
                k, _, v = stripped.partition(":")
                d[key][k.strip()] = _parse_scalar(v)
            continue
        mode = None
        k, _, v = raw.partition(":")
        k, v = k.strip(), v.strip()
        if k in LISTMAPS and v == "":
            d[k] = []
            mode = ("locs", k)
        elif k in NESTED and v == "":
            d[k] = {}
            mode = ("nested", k)
        elif k in LISTS:
            d[k] = _parse_list(v)
        else:
            d[k] = _parse_scalar(v)
    return d


# ---- document file (frontmatter + body) ------------------------------------
#
# The WHOLE body below the frontmatter is preserved verbatim across a re-write —
# a re-import updates the frontmatter and leaves a reader's notes untouched. Only
# a brand-new entry (no body yet) gets the default template body.

def parse_doc(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not m:
        raise ValueError(f"no frontmatter in {path}")
    fm = parse_frontmatter(m.group(1))
    fm["_body"] = m.group(2)          # verbatim; preserved on re-render
    return fm


def render_doc(fm):
    d = {k: v for k, v in fm.items() if k not in ("_body", "notes")}
    body = fm.get("_body")
    if not body or not body.strip():   # a fresh entry — seed a minimal body
        title = (fm.get("title") or "").strip()
        heading = f"{title} · {fm.get('id', '')}".strip(" ·")
        body = (f"\n# {heading}\n\n## Notes\n"
                f"<!-- The reader's notes on the work. The library holds no bytes; "
                f"source excerpts are a proverbs-domain (src) concern, not the "
                f"library's. -->\n")
    return f"---\n{emit_frontmatter(d)}\n---\n{body}"


# ---- collection seam -------------------------------------------------------

def load_collections(canon_path):
    """Return the set of declared `collection` facet values from library-canon.md.
    Lines like `  - philosophy-of-science   # note`; commented (#-led) lines ignored."""
    cols = set()
    if not os.path.isfile(canon_path):
        return cols
    in_block = False
    for raw in open(canon_path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if re.match(r"^\s*collections:\s*$", line):
            in_block = True
            continue
        if in_block:
            if line.lstrip().startswith("#"):
                continue
            m = re.match(r"^\s+-\s+([A-Za-z0-9][A-Za-z0-9_-]*)", line)
            if m:
                cols.add(m.group(1))
            elif line.strip() and not line.startswith(" "):
                in_block = False
    return cols


def load_setting(canon_path, key, default=None):
    """Read a simple `key: value` scalar from the seam (first uncommented match).
    Used for `title_similarity` (the fuzzy-dup threshold) and the `store` URL
    template (`gdrive:`). Returns `default` if absent."""
    if not os.path.isfile(canon_path):
        return default
    pat = re.compile(r"^\s*" + re.escape(key) + r":\s*(\S.*?)\s*$")
    for raw in open(canon_path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if line.lstrip().startswith("#"):
            continue
        m = pat.match(line)
        if m:
            return m.group(1).strip().strip('"')
    return default
