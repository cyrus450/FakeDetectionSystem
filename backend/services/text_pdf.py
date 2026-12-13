"""Printable, deterministic analysis from an owner's saved text snapshot."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

for name, file in (("TextRegular", "Vera.ttf"), ("TextBold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, file))
DARK = "#122343"
INK = "#263956"
MUTED = "#475D76"
ACCENT = "#116E75"
COLORS = {
    "ai": "#9D3652",
    "human": "#087563",
    "mixed": "#965514",
    "review": "#965514",
    "short": "#965514",
    "limited": "#965514",
}


def p(value, size=9, color=INK, bold=False, gap=0):
    font = "TextBold" if bold else "TextRegular"
    available = pdfmetrics.getFont(font).face.charWidths
    text = "".join(
        ch if ord(ch) in available or ch in "\n\t " else f"[U+{ord(ch):04X}]"
        for ch in str(value)
    )
    style = ParagraphStyle(
        "text",
        fontName=font,
        fontSize=size,
        leading=size * 1.43,
        textColor=HexColor(color),
        spaceAfter=gap,
        splitLongWords=True,
    )
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def table(head, rows, widths, pad=6):
    rules = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.35, HexColor("#DFE6EE")),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [HexColor("#F0F5FA"), white]),
    ]
    rows = [
        [
            v if isinstance(v, Paragraph) else p(v, 8.2, INK, i == 0)
            for i, v in enumerate(row)
        ]
        for row in rows
    ]
    if head:
        rows.insert(0, [p(h, 7.7, "#FFFFFF", True) for h in head])
        rules.append(("BACKGROUND", (0, 0), (-1, 0), HexColor(DARK)))
    for side in ("LEFT", "RIGHT", "TOP", "BOTTOM"):
        rules.append((side + "PADDING", (0, 0), (-1, -1), pad))
    return Table(
        rows, colWidths=widths, style=TableStyle(rules), repeatRows=int(bool(head))
    )


def pts(value):
    return "Unavailable" if value is None else f"{value * 100:+.2f} pp"


def render_pdf(payload):
    out = BytesIO()
    r = payload["report"]
    d, m, e = r["decision"], r["metadata"], r["evaluation"]
    number = payload["detection_id"]
    redacted = m.get("redacted", False)
    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        leftMargin=41,
        rightMargin=41,
        topMargin=65,
        bottomMargin=54,
        title=f"Text analysis {number}",
        author="AI Authenticity",
    )
    story = []

    def banner(canvas, document):
        width, height = A4
        canvas.saveState()
        canvas.setFillColor(HexColor(DARK))
        canvas.rect(0, height - 45, width, 45, stroke=0, fill=1)
        canvas.setFillColor(HexColor("#64E2D0"))
        for i, length in enumerate((15, 11, 15)):
            canvas.roundRect(47, height - 18 - 5 * i, length, 2, 1, fill=1, stroke=0)
        canvas.setFillColor(white)
        canvas.setFont("TextBold", 10)
        canvas.drawString(71, height - 26, "AI Authenticity")
        canvas.setFont("TextRegular", 8)
        canvas.drawRightString(
            width - 47, height - 26, f"TEXT ANALYSIS    /    REPORT  {number:06d}"
        )
        canvas.setStrokeColor(HexColor("#D7E0EC"))
        canvas.line(47, 44, width - 47, 44)
        canvas.setFillColor(HexColor(MUTED))
        canvas.drawString(
            47,
            26,
            ("Redacted" if redacted else "Private")
            + "    /    Review evidence and drafts before relying on this estimate",
        )
        canvas.drawRightString(width - 47, 26, f"{document.page:02d}")
        canvas.restoreState()

    def page(label, title, note):
        if story:
            story.append(PageBreak())
        story.extend(
            [
                p(label.upper(), 8, ACCENT, True, 5),
                p(title, 21, DARK, True, 6),
                p(note, 9.3, MUTED, gap=13),
            ]
        )

    def title(value):
        story.extend([Spacer(1, 12), p(value, 12, DARK, True, 6)])

    def notes(items):
        for i, text in enumerate(items, 1):
            story.append(p(f"{i:02}    {text}", 9, MUTED, gap=5))

    page("01   /   Document assessment", "Text analysis", m["filename"])
    story.extend(
        [p(d["label"], 19, COLORS[d["state"]], True, 5), p(d["reason"], 10, gap=10)]
    )
    story.append(
        table(
            ["Human score", "AI score", "Words analyzed", "Passages"],
            [
                [
                    p(f"{d['human_score']:.2%}", 13, ACCENT, True),
                    p(f"{d['ai_score']:.2%}", 13, "#9D3652", True),
                    p(f"{m['covered_words']:,} / {m['words']:,}", 12, DARK, True),
                    p(m["passages"], 12, DARK, True),
                ]
            ],
            [122, 122, 150, 106],
            9,
        )
    )
    title("Why this result")
    story.extend(
        [
            p(
                f"The human range ends at {d['low']:.2%} AI score. The AI range starts at {d['high']:.2%}. "
                "The middle range requires review. The scores describe model preference and cannot establish a writer's identity.",
                9.2,
                gap=6,
            ),
            p(d["effect"], 9.2, gap=5),
        ]
    )
    if d.get("benchmark_note"):
        title("Where the detector can be wrong")
        story.append(p(d["benchmark_note"], 9, COLORS["review"]))
    title("Source and coverage")
    story.append(
        table(
            [],
            [
                [
                    "Analyzed in UTC",
                    m["created_at"][:19].replace("T", " ")
                    + f"   /   Upload {payload['upload_id']}",
                ],
                [
                    "Source",
                    f"{m['format']}   /   {m['size_bytes']:,} bytes   /   {m['language']}",
                ],
                [
                    "Document",
                    f"{m['characters']:,} characters, {m['sentences']:,} sentence units, {m['paragraphs']:,} paragraphs, {m['minutes']} min read",
                ],
                ["Extraction", m["extraction"]],
                ["SHA-256", m["sha256"]],
                ["Runtime", f"{payload['model_name']}   /   {m['analysis_ms']:,} ms"],
            ],
            [110, 390],
        )
    )
    story.extend(
        [
            Spacer(1, 6),
            p(
                "The digest identifies the submitted bytes. Coverage refers to extracted text. A paragraph is separated by a blank line. Reading time uses 220 words per minute.",
                8.5,
                MUTED,
            ),
        ]
    )
    title("Verification steps")
    notes(r["checks"])

    page("02   /   Scoring", "Model comparison", r["method"]["formula"])
    rows = []
    for model in r["models"]:
        w = model["weight"]
        rows.append(
            [
                model["title"],
                f"{model['score']:.2%}",
                "Reference" if w is None else f"{w:+.4f}",
                "-" if w is None else pts(model["effect"]),
                model["detail"],
            ]
        )
    story.append(
        table(
            ["Model", "AI score", "Weight", "Effect", "What it measures"],
            rows,
            [100, 58, 64, 65, 213],
            5,
        )
    )
    title("Following the calculation")
    story.extend(
        [
            p(
                f"The intercept is {r['method']['intercept']:+.4f}. A logit is the logarithm of AI odds. The sigmoid transforms a combined value z to 1 / (1 + exp(-z)). Each weight was fitted on separate development data.",
                9,
                gap=6,
            ),
            p(
                "Effect is the change in percentage points (pp) relative to replacing one input with 50%. It can be negative. Reference models carry no vote. Displayed scores are word-weighted passage averages. The calculation uses unrounded values.",
                9,
                gap=6,
            ),
            p(r["method"]["rule"], 9, gap=6),
            p(
                "Encoder token counts include every window, excluding special start and end tokens. "
                + ", ".join(f"{k} {v:,}" for k, v in m["tokens"].items()),
                8.7,
                MUTED,
            ),
        ]
    )
    title("Limits of this analysis")
    notes(r["limitations"])

    for i, group in enumerate(r["measurements"][:2]):
        page(f"0{i + 3}   /   Measurements", group["title"], group["note"])

        def readings(g):
            return table(
                ["Measurement", "Value", "Interpretation"],
                [
                    [
                        v["title"],
                        "Unavailable"
                        if v["value"] is None
                        else f"{v['value']:.4g} {v['unit']}",
                        v["detail"],
                    ]
                    for v in g["readings"]
                ],
                [113, 94, 293],
                5,
            )

        story.append(readings(group))
        if i:
            g = r["measurements"][2]
            title(g["title"])
            story.append(p(g["note"], 9, MUTED, gap=5))
            story.append(readings(g))
            title("Reading passage highlights")
            story.append(p(r["method"]["removal"], 9.2))
            title("Document scope")
            story.append(
                p(
                    "The full export includes extracted passages. Characters outside the embedded font are shown with Unicode codes. The JSON report retains the original Unicode text. The redacted version omits the filename, source digest and writing.",
                    9.2,
                )
            )

    page(
        "05   /   Passage evidence",
        "Passage overview",
        "Each row covers a distinct section of the extracted text. Passage labels indicate which score range the section falls into. They are exploratory, especially for short passages.",
    )
    story.append(
        table(
            ["Passage", "Words", "Sentence units", "AI score", "Range", "Effect"],
            [
                [
                    v["id"],
                    v["words"],
                    len(v["sentences"]),
                    f"{v['score']:.2%}",
                    p(v["band"].title(), 8.5, COLORS[v["band"]], True),
                    pts(v["change"]),
                ]
                for v in r["passages"]
            ],
            [62, 63, 111, 83, 81, 100],
        )
    )
    title("Sentence removal checks")
    changes = [
        [v["id"], j + 1, s["words"], pts(s["change"])]
        for v in r["passages"]
        for j, s in enumerate(v["sentences"])
        if s["change"] is not None
    ]
    if changes:
        story.append(
            table(
                ["Passage", "Sentence", "Words", "Effect on passage"],
                changes,
                [100, 100, 100, 200],
            )
        )
    else:
        story.append(
            p("No sentence met the length and remaining-context requirements.")
        )
    story.extend([Spacer(1, 8), p(r["method"]["removal"], 8.8, MUTED)])

    page(
        "06   /   Evaluation",
        "Measured performance",
        "Binary accuracy uses a 50% cutoff. The remaining counts use the review thresholds before upload screening. Rows overlap. MAGE rewrites reuse human controls. TextSight has many more human than AI samples. See the next page for class counts.",
    )
    rows = []
    for name, s in e["heldout"].items():
        rows.append(
            [
                name,
                s["n"],
                f"{s['accuracy']:.2%}",
                f"{s['ci'][0]:.1%} - {s['ci'][1]:.1%}",
                s["review"],
                s["false_flags"],
                s["misses"],
            ]
        )
    story.append(
        table(
            [
                "Cohort",
                "Texts",
                "Accuracy",
                "95% interval",
                "Review",
                "Flags",
                "Misses",
            ],
            rows,
            [128, 44, 68, 105, 55, 49, 51],
            5,
        )
    )
    title("How this was tested")
    story.extend(
        [
            p(
                "DetectRL-X contains paired human and AI excerpts. Qwen-Max was excluded from local model fitting. MAGE GPT-4 and paraphrase tests use different domains from the MAGE development split. Rewritten human passages are a separate stress test for AI assistance. Upstream training overlap is unknown.",
                9,
                gap=6,
            ),
            p(
                "Development groups were kept separate for feature fitting, combining scores, model selection and threshold setting. We selected the lowest validation Brier score. No universal false-positive rate can be promised.",
                9,
                gap=6,
            ),
        ]
    )
    mix = e["mixed"]
    title("Controlled mixtures")
    story.append(
        p(
            f"Opposing signals appeared in {mix['conflicting']} of {mix['pairs']} paired human and AI excerpts. Among {mix['controls_per_class']} pairs per control class, {mix['human_controls']} human pairs and {mix['ai_controls']} generated pairs also triggered the rule. The experiment assumes known boundaries. Real edits can be harder to spot.",
            9,
        )
    )

    page(
        "07   /   Decision quality",
        "Review and errors",
        "Balanced accuracy averages the two class success rates at 50%. Coverage, correct calls, human false flags and AI recall use the final thresholds. Review cases count toward the total but receive no directional verdict.",
    )
    rows = []
    for name, s in e["heldout"].items():
        rows.append(
            [
                name,
                s["human"],
                s["ai"],
                f"{s['balanced_accuracy']:.2%}",
                f"{s['coverage']:.1%}",
                s["correct"],
                f"{s['flag_rate']:.1%}",
                f"{s['ai_recall']:.1%}",
            ]
        )
    story.append(
        table(
            [
                "Cohort",
                "Human",
                "AI",
                "Balanced",
                "Coverage",
                "Correct",
                "Flag rate",
                "AI recall",
            ],
            rows,
            [118, 53, 40, 63, 59, 55, 56, 56],
            4,
        )
    )
    if "challenge_sources" in e:
        title("Independent challenge")
        story.append(
            p(
                "TextSight passages were reserved until the revised scoring rule was fixed. Small generator samples give uncertain rates. The table shows raw counts by dataset source.",
                9,
                gap=5,
            )
        )
        story.append(
            table(
                ["Source", "Label", "Texts", "Human call", "Review", "AI call"],
                [
                    [
                        k,
                        "AI" if v["label"] else "Human",
                        v["n"],
                        v["calls_human"],
                        v["n"] - v["calls_human"] - v["calls_ai"],
                        v["calls_ai"],
                    ]
                    for k, v in e["challenge_sources"].items()
                ],
                [160, 65, 52, 79, 68, 76],
                4,
            )
        )

    page(
        "08   /   Model quality",
        "Detection metrics",
        "The positive class is AI writing. These metrics use every excerpt before review. The operating rules can withhold decisions even when the model has a leading class.",
    )
    rows = []
    for name, s in e["heldout"].items():
        rows.append(
            [name]
            + [
                f"{s[k]:.1%}"
                for k in (
                    "precision",
                    "recall",
                    "specificity",
                    "f1",
                    "auc",
                    "average_precision",
                )
            ]
            + [f"{s['brier']:.3f}", f"{s['ece']:.3f}"]
        )
    story.append(
        table(
            ["Cohort", "Prec.", "Recall", "Spec.", "F1", "AUC", "AP", "Brier", "ECE"],
            rows,
            [124, 47, 48, 47, 47, 47, 47, 46, 47],
            4,
        )
    )
    title("Individual model comparison")
    story.append(
        p(
            "Binary accuracy for each model on its own at 50%. Results depend on the writing source and the balance between classes.",
            9,
            gap=6,
        )
    )
    story.append(
        table(
            ["Model", *e["individual"].keys()],
            [
                [
                    v["title"],
                    *[
                        f"{group[v['key']]['accuracy']:.2%}"
                        for group in e["individual"].values()
                    ],
                ]
                for v in r["models"]
            ],
            [155] + [345 / len(e["individual"])] * len(e["individual"]),
            4,
        )
    )

    page(
        "09   /   Reference",
        "Glossary and method",
        "The evaluation uses publisher labels. English excerpts contain 80 to 128 whitespace-separated words. Scores cannot verify authorship.",
    )
    story.append(table([], r["glossary"], [145, 355], 4))
    title("Model development")
    c = e["counts"]
    story.append(
        p(
            f"The local classifiers used {c['train']:,} excerpts. Separate sets combined the scores ({c['stack']:,}), compared candidate systems ({c['validation']:,}) and set decision thresholds ({c['threshold']:,}). The final scores use the unrounded outputs of the selected model.",
            9,
            gap=6,
        )
    )
    if "pilot" in e:
        story.append(
            p(
                f"The first version reached {e['pilot']['DetectRL-X']:.2%} on DetectRL-X and {e['pilot']['MAGE']:.2%} on MAGE at 50%. The gap prompted broader calibration using separate MAGE development examples. Those two tests were revisited. TextSight was reserved for a fresh test.",
                9,
                gap=6,
            )
        )
    story.append(p("Evaluation data fingerprint (SHA-256)", 8.5, ACCENT, True, gap=3))
    story.append(p(e["manifest_sha256"], 8))
    story.append(p("Local classifier weights (SHA-256)", 8.5, ACCENT, True, gap=3))
    story.append(p(e["weights_sha256"], 8))

    if not redacted:
        page(
            "10   /   Source text",
            "Annotated passages",
            "Read these passages with the score table. A sentence number refers to its position within the passage. Colour indicates score direction only.",
        )
        for item in r["passages"]:
            story.append(Spacer(1, 8))
            story.append(
                KeepTogether(
                    [
                        p(
                            f"Passage {item['id']}   /   {item['words']} words    /    AI {item['score']:.2%}    /    {item['band'].title()}",
                            10,
                            COLORS[item["band"]],
                            True,
                            4,
                        ),
                        p(
                            "   |   ".join(
                                f"{k} {v:.1%}" for k, v in item["signals"].items()
                            ),
                            7.7,
                            MUTED,
                            gap=5,
                        ),
                    ]
                )
            )
            for j, s in enumerate(item["sentences"], 1):
                snippet = item["text"][s["start"] : s["end"]].strip()
                change = s["change"]
                label = f"{j}. " if change is None else f"{j}. [{pts(change)}] "
                color = (
                    INK if change is None else COLORS["ai" if change > 0 else "human"]
                )
                story.append(p(label + snippet, 9, color, gap=4))
    doc.build(story, onFirstPage=banner, onLaterPages=banner)
    return out.getvalue()
