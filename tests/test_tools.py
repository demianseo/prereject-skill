import datetime
import json
import os
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "prereject-intake", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "prereject-ledger", "scripts"))
import extract  # noqa: E402
import ledger  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'


def make_docx(path):
    body = (
        '<w:p><w:r><w:t>Problem statement</w:t></w:r></w:p>'
        '<w:p><w:r><w:t>We help </w:t></w:r><w:r><w:t>farmers.</w:t></w:r></w:p>'
        '<w:p><w:r><w:br w:type="page"/><w:t>Team</w:t></w:r></w:p>'
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", '<w:document %s><w:body>%s</w:body></w:document>' % (W, body))


def make_pptx(path):
    with zipfile.ZipFile(path, "w") as z:
        for n, text in ((2, "Market"), (1, "Title slide"), (10, "Ask")):
            z.writestr("ppt/slides/slide%d.xml" % n,
                       '<p:sld xmlns:p="x" %s><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:sld>' % (A, text))


class Extract(unittest.TestCase):
    def test_docx_splits_on_page_breaks(self):
        d = tempfile.mkdtemp()
        make_docx(os.path.join(d, "a.docx"))
        pages = extract.docx_pages(os.path.join(d, "a.docx"))
        self.assertEqual(len(pages), 2)
        self.assertIn("We help farmers.", pages[0])
        self.assertEqual(pages[1], "Team")

    def test_pptx_slides_in_numeric_order(self):
        d = tempfile.mkdtemp()
        make_pptx(os.path.join(d, "a.pptx"))
        self.assertEqual(extract.pptx_slides(os.path.join(d, "a.pptx")), ["Title slide", "Market", "Ask"])

    def test_structure_counts_per_marker(self):
        table = extract.structure(extract.with_markers("Slide", ["abcd", "ab"]))
        self.assertIn("| Slide 1 | 4 | 67% |", table)
        self.assertIn("| total | 6 | |", table)
        self.assertIn("No page markers", extract.structure("plain text"))

    def test_main_writes_marked_text(self):
        d = tempfile.mkdtemp()
        make_pptx(os.path.join(d, "a.pptx"))
        out = os.path.join(d, "out.txt")
        self.assertEqual(extract.main(["extract.py", os.path.join(d, "a.pptx"), out]), 0)
        with open(out, encoding="utf-8") as f:
            self.assertTrue(f.read().startswith("[Slide 1]\nTitle slide"))
        self.assertEqual(extract.main(["extract.py", os.path.join(d, "a.hwp"), out]), 2)


class Ledger(unittest.TestCase):
    def test_predict_outcome_summary(self):
        entries = []
        r = {"programName": "City hackathon", "verdict": {"improvementScore": 88, "standing": "top"}}
        e = ledger.predict(entries, r, today=datetime.date(2026, 12, 1))
        ledger.predict(entries, {"programName": "Grant", "verdict": {"improvementScore": 47, "standing": "cut-risk"}})
        ledger.record_outcome(entries, e["id"], "fail", "document")
        s = ledger.summarize(entries)
        self.assertEqual(s, {"decided": 1, "pending": 1, "highDecided": 1, "highPassed": 0})
        self.assertIn("Of those, passed: 0", ledger.show(entries))

    def test_selection_verdict_is_stored_as_standing(self):
        e = ledger.predict([], {"mode": "selection", "selection": {"verdict": "below"}, "verdict": {"improvementScore": 60}})
        self.assertEqual((e["mode"], e["standing"]), ("selection", "below"))

    def test_bad_outcome_rejected(self):
        entries = []
        e = ledger.predict(entries, {"verdict": {"improvementScore": 50}})
        with self.assertRaises(ValueError):
            ledger.record_outcome(entries, e["id"], "maybe", "document")
        with self.assertRaises(KeyError):
            ledger.record_outcome(entries, "nope", "pass", "final")

    def test_save_and_load_roundtrip(self):
        path = os.path.join(tempfile.mkdtemp(), "nested", "ledger.json")
        ledger.save(path, [{"id": "x"}])
        self.assertEqual(ledger.load(path), [{"id": "x"}])
        with open(path, encoding="utf-8") as f:
            json.load(f)


if __name__ == "__main__":
    unittest.main()
