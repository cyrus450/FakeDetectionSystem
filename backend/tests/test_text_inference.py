"""Document-level invariants and actual local model checks."""

import unittest
from io import BytesIO
from zipfile import ZipFile

from fastapi import HTTPException
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from backend.ai.text.calibration import REPORT, SIGNALS, assets, decide
from backend.ai.text.features import sentences
from backend.ai.text.inference import UnsupportedText, text_inference, validate
from backend.ai.text.preprocessing import segment, text_preprocessor
from backend.services.text_documents import extract

SAMPLE = """The carpenter brought a map of the old library with him on Tuesday. He spread it across my desk and placed a chipped coffee mug on each corner. The room marked as a kitchen was now full of travel books. Someone had drawn the old sink in pencil, right under the shelf where we keep the local bus schedules. I took a photograph so the volunteers could compare the pipes with the marks on the floor.

We spent the next morning moving the shelves a little further apart. A visitor left a folded note inside a copy of the town directory. She had written down the names of three families who lived above the shop before the council moved in. One of the names belonged to a woman I had met at the market the previous Saturday. I put the note in a clean envelope and added it to the box marked OrchardLane."""


class TextTests(unittest.TestCase):
    def test_offsets_and_tail(self):
        for n in (5, 80, 180, 181, 244, 512, 1280, 12000):
            text = " ".join(
                (str(i) + (" 🪁.\n\n" if i % 15 == 0 else "")) for i in range(n)
            ).strip()
            spans = segment(text)
            self.assertEqual("".join(text[a:b] for a, b, _ in spans), text)
            self.assertEqual(sum(w for a, b, w in spans), len(text.split()))
            for a, b, w in spans:
                if n >= 80:
                    self.assertTrue(80 <= w <= 180)
                t = text[a:b]
                self.assertEqual("".join(t[i:j] for i, j in sentences(t)), t)
        self.assertEqual(
            text_preprocessor.clean_text("  A\r\n\r\nB\tcafe\u0301  "), "A\n\nB\tcafé"
        )

    def test_decision_boundaries(self):
        self.assertEqual(decide([0.1, 0.8], [100, 100], 0.2, 0.8)[0], "mixed")
        self.assertEqual(decide([0.1, 0.8], [100, 30], 0.2, 0.8)[0], "review")
        self.assertEqual(decide([0.1, 0.3], [100, 100], 0.2, 0.8)[0], "human")
        self.assertEqual(decide([0.8], [100], 0.2, 0.8)[0], "ai")

    def test_invalid_prose(self):
        for source in (
            "",
            "one two",
            "123 " * 101,
            "hello " * 12001,
            "x" * 100001,
            "यह एक लंबा परीक्षण है और यह हिंदी में लिखा गया था।",
            "La lecture et la musique sont les deux activités que je préfère pendant les longs mois de vacances dans la région. "
            * 3,
        ):
            with self.assertRaises(UnsupportedText):
                validate(source)

    def test_extraction(self):
        self.assertEqual(extract("a.TXT", b"\xef\xbb\xbfhello")[0], "hello")
        b = BytesIO()
        with ZipFile(b, "w") as z:
            z.writestr("[Content_Types].xml", "<Types/>")
            z.writestr(
                "word/document.xml",
                """<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>
            <w:p><w:r><w:t>my first line</w:t></w:r></w:p>
            <w:tbl><w:tr><w:tc><w:p><w:r><w:t>another line</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
            </w:body></w:document>""",
            )
        self.assertEqual(
            extract("a.docx", b.getvalue())[0], "my first line\n\nanother line"
        )
        data = BytesIO()
        canvas = Canvas(data)
        for message in ("first page", "last page"):
            canvas.drawString(20, 100, message)
            canvas.showPage()
        canvas.save()
        text, note = extract("a.pdf", data.getvalue())
        self.assertIn("first page", text)
        self.assertIn("last page", text)
        self.assertIn("2 PDF pages", note)

    def test_printed_line_wraps_do_not_change_passages(self):
        from reportlab.lib.utils import simpleSplit

        data = BytesIO()
        canvas = Canvas(data)
        for paragraph in SAMPLE.split("\n\n"):
            for i, line in enumerate(simpleSplit(paragraph, "Helvetica", 12, 450)):
                canvas.drawString(20, 750 - 17 * i, line)
            canvas.showPage()
        canvas.save()
        text, _ = extract("wrapped.pdf", data.getvalue())
        self.assertEqual(text, SAMPLE)
        self.assertEqual(segment(text), segment(SAMPLE))
        self.assertEqual(list(sentences(text)), list(sentences(SAMPLE)))

    def test_blank_and_password_protected_pdfs(self):
        for encrypt in (False, True):
            pdf = PdfWriter()
            pdf.add_blank_page(width=40, height=100)
            if encrypt:
                pdf.encrypt("sample")
            b = BytesIO()
            pdf.write(b)
            with self.assertRaises(HTTPException) as e:
                extract("a.pdf", b.getvalue())
            self.assertEqual(e.exception.status_code, 422)

    @unittest.skipUnless(
        REPORT.exists() and SIGNALS.exists(), "Requires local release artifacts"
    )
    def test_release_integrity(self):
        data, _ = assets()
        self.assertLessEqual(data["low"], 0.35)
        self.assertGreaterEqual(data["high"], 0.65)
        self.assertEqual(
            data["selected"],
            min(
                data["candidates"],
                key=lambda k: data["candidates"][k]["validation"]["brier"],
            ),
        )
        for m in data["heldout"].values():
            (tn, fp), (fn, tp) = m["confusion"]
            self.assertEqual(tn + fp + fn + tp, m["n"])
            self.assertAlmostEqual(m["accuracy"], (tp + tn) / m["n"])
            self.assertEqual(
                m["n"], m["correct"] + m["review"] + m["false_flags"] + m["misses"]
            )
        self.assertEqual(
            sum(row["n"] for row in data["challenge_sources"].values()),
            data["heldout"]["TextSight"]["n"],
        )

    @unittest.skipUnless(SIGNALS.exists(), "Requires local text weights")
    def test_actual_long_inference(self):
        text = "\n\n".join([SAMPLE] * 5)
        report = text_inference.analyze(text)
        self.assertGreater(len(text_preprocessor.preprocess(text)["input_ids"]), 1)
        self.assertEqual(report["metadata"]["covered_words"], len(text.split()))
        self.assertEqual("".join(p["text"] for p in report["passages"]), text)
        self.assertTrue(all(x > 512 for x in report["metadata"]["tokens"].values()))
        changes = [
            s
            for p in report["passages"]
            for s in p["sentences"]
            if s["change"] is not None
        ]
        self.assertEqual(len(changes), 10)
        self.assertAlmostEqual(
            report["decision"]["ai_score"],
            sum(p["score"] * p["words"] for p in report["passages"])
            / len(text.split()),
        )
        self.assertEqual(
            text_inference.predict("Artificial Intelligence is changing education.")[
                "prediction"
            ],
            "inconclusive",
        )
