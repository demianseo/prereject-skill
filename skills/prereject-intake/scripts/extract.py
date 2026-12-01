#!/usr/bin/env python3
"""prereject extract — turn a submission file into reviewable text.

  extract.py <file.docx|file.pptx|file.txt|file.md> <out.txt>
      Writes the text with [Page N] / [Slide N] markers and prints a
      structure table (characters per page or slide) to stdout.
  extract.py stats <file.txt>
      Prints the structure table for text that already has markers
      (for example a PDF that Claude read and wrote out page by page).

PDF is not parsed here: Claude reads PDFs natively, page by page. Standard
library only, no network. Python 3.8+.
"""
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
MARKER = re.compile(r"^\[(Page|Slide) (\d+)\]\s*$", re.M)


def docx_pages(path):
    """Split on explicit page breaks and Word's last-rendered page breaks."""
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    body = root.find(W + "body")
    pages = [[]]
    for para in body.iter(W + "p"):
        line = []
        for node in para.iter():
            if node.tag == W + "lastRenderedPageBreak" or (node.tag == W + "br" and node.get(W + "type") == "page"):
                if line or pages[-1]:
                    pages[-1].append("".join(line))
                    line = []
                    pages.append([])
            elif node.tag == W + "t" and node.text:
                line.append(node.text)
            elif node.tag == W + "tab":
                line.append("\t")
        pages[-1].append("".join(line))
    out = ["\n".join(l for l in p if l.strip()) for p in pages]
    return [p for p in out if p.strip()] or [""]


def pptx_slides(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
        names.sort(key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
        slides = []
        for n in names:
            root = ET.fromstring(z.read(n))
            paras = []
            for p in root.iter(A + "p"):
                t = "".join(r.text or "" for r in p.iter(A + "t"))
                if t.strip():
                    paras.append(t)
            slides.append("\n".join(paras))
    return slides


def with_markers(kind, parts):
    return "\n\n".join("[%s %d]\n%s" % (kind, i + 1, p) for i, p in enumerate(parts)).strip() + "\n"


def structure(text):
    marks = list(MARKER.finditer(text))
    if not marks:
        return "No page markers — pasted text. %d characters." % len(text.strip())
    rows = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end():end].strip()
        rows.append((m.group(1), int(m.group(2)), len(body)))
    total = sum(r[2] for r in rows) or 1
    lines = ["| unit | characters | share |", "|---|---|---|"]
    lines += ["| %s %d | %d | %d%% |" % (k, n, c, round(c * 100 / total)) for k, n, c in rows]
    lines.append("| total | %d | |" % total)
    return "\n".join(lines)


def main(argv):
    if len(argv) == 3 and argv[1] == "stats":
        with open(argv[2], encoding="utf-8") as f:
            print(structure(f.read()))
        return 0
    if len(argv) != 3 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) == 2 else 2
    src, out = argv[1], argv[2]
    low = src.lower()
    if low.endswith(".docx"):
        text = with_markers("Page", docx_pages(src))
    elif low.endswith(".pptx"):
        text = with_markers("Slide", pptx_slides(src))
    elif low.endswith((".txt", ".md")):
        with open(src, encoding="utf-8") as f:
            text = f.read()
    else:
        print("Unsupported file type. PDF: read it page by page and write [Page N] markers yourself. "
              "HWP: use https://prereject.aithor.biz (reads .hwp in the browser).", file=sys.stderr)
        return 2
    with open(out, "w", encoding="utf-8") as f:
        f.write(text)
    print(structure(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
