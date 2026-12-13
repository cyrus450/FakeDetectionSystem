"""Build a printable report from the stored snapshot without running inference again."""

import base64
from io import BytesIO
from xml.sax.saxutils import escape

from PIL import Image as PILImage
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

for name, path in (("Vera", "Vera.ttf"), ("VeraBold", "VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(name, path))

NAVY, INK, MUTED, TEAL = "#101D36", "#172B46", "#455C75", "#007970"
LINE, TINT = "#DCE5ED", "#F1F6FA"
W = 500


def p(text, size=9, color=INK, bold=False, gap=0):
    # All dynamic strings, including original file names, are plain text.
    value = "".join(c for c in str(text) if c.isprintable())
    return Paragraph(
        escape(value),
        ParagraphStyle(
            "text",
            fontName="VeraBold" if bold else "Vera",
            fontSize=size,
            leading=size * 1.42,
            textColor=HexColor(color),
            spaceAfter=gap,
        ),
    )


def table(rows, widths, *, header=False, pad=7, shade=True):
    rules = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.45, HexColor(LINE))]
    for side in ("TOP", "BOTTOM", "LEFT", "RIGHT"):
        rules.append((side + "PADDING", (0, 0), (-1, -1), pad))
    if shade:
        rules.append(("ROWBACKGROUNDS", (0, 0), (-1, -1), [HexColor(TINT), white]))
    if header:
        rules.append(("BACKGROUND", (0, 0), (-1, 0), HexColor(NAVY)))
    return Table(rows, colWidths=widths, style=TableStyle(rules), repeatRows=int(header))


def picture(data, width, height):
    im = Image(BytesIO(base64.b64decode(data.split(",", 1)[1])), width, height, kind="proportional")
    im.hAlign = "CENTER"
    return im


def render_pdf(payload):
    out = BytesIO()
    number = payload["detection_id"]
    doc = SimpleDocTemplate(
        out,
        pagesize=A4,
        topMargin=65,
        bottomMargin=54,
        leftMargin=41,
        rightMargin=41,
        title=f"Image analysis {number}",
        author="AI Authenticity",
    )
    r = payload["report"]
    e, d, m, ai = r["evidence"], r["decision"], r["metadata"], r["ai_detector"]
    images, faces = r["visuals"]["files"], r["face_analysis"]
    story = []

    def banner(canvas, document):
        canvas.saveState()
        width, height = A4
        canvas.setFillColor(HexColor(NAVY))
        canvas.rect(0, height - 45, width, 45, fill=1, stroke=0)
        canvas.setFillColor(HexColor("#64E1CD"))
        canvas.roundRect(47, height - 30, 14, 14, 3, fill=1, stroke=0)
        canvas.setFont("VeraBold", 10)
        canvas.setFillColor(white)
        canvas.drawString(70, height - 27, "AI Authenticity")
        canvas.setFont("Vera", 8)
        canvas.drawRightString(width - 47, height - 26, f"IMAGE ANALYSIS     /     REPORT  {number:06d}")
        canvas.setStrokeColor(HexColor(LINE))
        canvas.line(47, 44, width - 47, 44)
        canvas.setFillColor(HexColor(MUTED))
        canvas.drawString(47, 26, "Private report    /    Model estimates require independent verification")
        canvas.drawRightString(width - 47, 26, f"{document.page:02d}")
        canvas.restoreState()

    def section(label, title, note):
        if story:
            story.append(PageBreak())
        story.extend(
            [p(label.upper(), 8, TEAL, True, 5), p(title, 22, NAVY, True, 5), p(note, 9.5, MUTED, gap=14)]
        )

    def subtitle(label):
        story.extend([Spacer(1, 14), p(label, 12, NAVY, True, 6)])

    def fields(items):
        story.append(table([[p(k, 8.5, MUTED, True), p(v, 8.5)] for k, v in items], [121, W - 121], pad=6))

    def points(items):
        for i, text in enumerate(items, 1):
            story.append(p(f"{i:02}    {text}", 9.2, MUTED, gap=6))

    origin = r.get("origin")
    visual = r.get("visual_analysis")
    a = r.get("assessment")
    signed = d.get("basis") == "signed"
    color = {"Fake": "#AC304E", "Real": TEAL, "Inconclusive": "#905100"}[d["prediction"]]
    section("01   /   Assessment", "Image analysis", m["filename"])
    leading = d.get("visual_score", d["confidence"])
    hero = [
        p(
            "SIGNED AI DECLARATION"
            if signed
            else "MANUAL REVIEW"
            if d["manual_review"]
            else "MODEL PREDICTION",
            8,
            color,
            True,
            3,
        ),
        p(d.get("label", d["prediction"]), 18, color, True, 4),
        p(r["explanation"]["summary"], 9.5, INK, gap=10),
        p(
            "Visual check alone · " + d["visual_prediction"]
            if signed
            else f"Photo {d['components']['real']:.1%}   /   Synthetic or edited {d['components']['fake']:.1%}"
            if a
            else f"Visual only     Real   {d['components']['real']:.2%}       Fake   {d['components']['fake']:.2%}",
            9,
            NAVY,
            True,
            4,
        ),
        p(d["model"], 8.5, MUTED),
    ]
    story.append(table([[picture(images["original"], 178, 162), hero]], [205, 295], pad=12))
    subtitle("Reading the result")
    story.extend(
        [
            p(d["route"], 9.5, gap=6),
            p(
                "This result is based on a validated AI declaration. There is no numeric confidence for a signature. See the visual checks for conflicting estimates."
                if signed
                else f"The leading visual score is {leading:.2%}. A score below {d['review_below']:.0%} requires review. "
                "Tiny or uniform frames and missing specialists also require review. Neither class score measures accuracy.",
                9,
                MUTED,
            ),
        ]
    )
    subtitle("Source record")
    fields(
        [
            (
                "Analyzed in UTC",
                m["created_at"].replace("T", " ")[:19] + f"     /     Upload {payload['upload_id']}",
            ),
            (
                "Encoded image",
                f"{m['format']}   /   {m['width']} × {m['height']} px   /   {m['color_mode']}   /   {m['size_bytes']:,} bytes",
            ),
            (
                "EXIF",
                ("Present" if m["exif_present"] else "Absent")
                + f"    /    Orientation applied {m['orientation']}",
            ),
            *(
                [
                    (
                        "Multi-picture JPEG",
                        f"Only the primary photo was analyzed out of {m['image_count']} images.",
                    )
                ]
                if m.get("container") == "MPO"
                else []
            ),
            ("SHA-256", m["sha256"]),
        ]
    )
    story.extend(
        [
            Spacer(1, 7),
            p(
                "The digest identifies the uploaded bytes. EXIF can be removed or edited and cannot prove origin.",
                8.5,
                MUTED,
            ),
        ]
    )
    subtitle("Verification steps")
    points(r["professional_report"]["recommendation"])

    if origin:
        section("01B   /   Provenance", "Source and edit history", origin["note"])
        fields(
            [
                ("Credential status", origin["status"].title()),
                ("Issuer", origin.get("issuer") or "No verified AI issuer"),
                ("Signing service", origin.get("signer") or "Unknown"),
                (
                    "Declared creation tool",
                    origin.get("agent") or "Unknown. No exact tool or model version established.",
                ),
                (
                    "Decision basis",
                    f"{d['prediction']}  /  {d['basis']}  /  Visual result alone: {d['visual_prediction']}",
                ),
            ]
        )
        if origin["timeline"]:
            subtitle("Signed actions in sequence")
            rows = [
                [
                    p(x, 8, "#FFFFFF", True)
                    for x in ("Action", "Signed statement", "Signer and reported time")
                ]
            ]
            for action in origin["timeline"]:
                rows.append(
                    [
                        p(action["action"].replace("c2pa.", ""), 8.5, TEAL, True),
                        p(
                            "  /  ".join(
                                filter(None, [action["description"], action["type"], action["agent"]])
                            )
                            or "No details",
                            8.5,
                        ),
                        p(
                            "  /  ".join(
                                filter(None, [action["signer"], action["time"], action["algorithm"]])
                            ),
                            8,
                        ),
                    ]
                )
            story.append(table(rows, [82, 232, 186], header=True))
        subtitle("Watermarks and file metadata")
        story.append(p(origin["watermark_note"], 9, MUTED, gap=6))
        fields(
            [
                ("Watermarks", " ".join(origin["watermarks"]) or "No signed declaration"),
                (
                    "Unsigned metadata",
                    "See capture and processing on the next page."
                    if a
                    else ", ".join(f"{k} = {v}" for k, v in origin["tags"].items())
                    or "No selected camera or workflow tags",
                ),
                ("Trust store SHA-256", origin["anchor_sha256"]),
                ("Validation notices", ", ".join(origin.get("notices", [])) or "None reported"),
            ]
        )
        if a:
            section("01C   /   Camera and edits", "Capture and processing", a["limitations"])
            fields(
                [
                    ("Image origin", a["origin"]),
                    ("Camera tag", a["camera"] or "Unknown"),
                    (
                        "Editing",
                        a["edits"] + "    /    " + (a["edit_tool"] or "No selected editing tool named"),
                    ),
                    ("Portrait", a["face"]),
                    (
                        "Source",
                        a["source_status"] + "    /    " + (a["tool"] or "No reliable source identified"),
                    ),
                ]
            )
            subtitle("Unsigned file details")
            fields(
                list(a["signals"].items())
                or [("Camera and editor", "No selected tags. This gives no evidence for either class.")]
            )
            story.append(Spacer(1, 7))
            story.append(
                p(
                    "A composite field can describe multiple exposures. HDR combines tonal detail. ISO describes sensitivity, aperture the lens opening, exposure the light collection time and focal length the lens geometry. Editor credits and XMP source hints describe a possible workflow. They cannot authenticate the file or establish the extent of editing.",
                    8.5,
                    MUTED,
                )
            )
            if visual.get("scan"):
                section(
                    "01D   /   Regional scan",
                    "Nine overlapping windows",
                    "Guard evaluated each window in isolation. Captions give the artificial-image score and bounds on the oriented frame in pixels, measured from the top left. The thumbnails use a reduced preview.",
                )
                cells = []
                with PILImage.open(
                    BytesIO(base64.b64decode(images["original"].split(",", 1)[1]))
                ) as preview:
                    width, height = visual["size"]
                    for b in visual["scan"]:
                        box = [
                            round(k * scale)
                            for k, scale in zip(
                                b["box"], [preview.width / width, preview.height / height] * 2
                            )
                        ]
                        img = preview.crop(box)
                        buf = BytesIO()
                        img.convert("RGB").save(buf, format="JPEG", quality=87)
                        thumb = Image(buf, 136, 98, kind="proportional")
                        thumb.hAlign = "CENTER"
                        cells.append(
                            [
                                thumb,
                                Spacer(1, 4),
                                p(f"{b['type']}    /    {b['score']:.2%}", 9, TEAL, True),
                                p(str(b["box"]), 7.4, MUTED),
                            ]
                        )
                story.append(table([cells[i : i + 3] for i in range(0, 9, 3)], [W / 3] * 3, pad=6))
                story.extend(
                    [
                        Spacer(1, 8),
                        p(
                            "These context windows do not vote in the final blend. High values can reflect sharp edges, smoothing or JPEG texture. This grid does not establish an edit boundary.",
                            8.5,
                            MUTED,
                        ),
                    ]
                )
            else:
                section(
                    "01D   /   Capture",
                    "Pixel sampling",
                    "The regional scan requires both dimensions to reach 384 pixels and a working region model.",
                )
            if visual.get("sampling"):
                subtitle("Central crop measurements")
                story.append(
                    p(
                        "Up to 512 × 512 native pixels. These measurements are diagnostic only.",
                        8.5,
                        MUTED,
                        gap=6,
                    )
                )
                fields([(q["title"], q["value"] + "    /    " + q["detail"]) for q in visual["sampling"]])
        if visual:
            section(
                "01E   /   Visual evidence" if a else "01C   /   Visual evidence",
                "Source estimate and local checks",
                "The attribution model compares learned visual features with 15 generator families. Cosine similarity describes feature alignment. It is not a probability.",
            )
            src = visual["source"]
            fields(
                [
                    ("Family estimate", src["estimate"] or "Withheld"),
                    (
                        "Similarity and margin",
                        f"{src['similarity']:.3f} similarity, {src['margin']:.3f} ahead of the next family",
                    ),
                    (
                        "Eligibility",
                        "Requires agreement with the nearest class, similarity of at least 0.65, margin of at least 0.20, generation score of at least 90%, and a clear visual result without a signed AI declaration.",
                    ),
                    (
                        "Visual result",
                        d["visual_prediction"]
                        + f" · photographic {d['components']['real']:.2%}, synthetic or edited {d['components']['fake']:.2%}. "
                        + (" ".join(d["visual_warnings"]) or "No review trigger"),
                    ),
                ]
            )
            subtitle("Native image regions")
            story.append(
                p(
                    "Guard evaluates the whole image and individual crops. Coordinates are left, top, right and bottom on the oriented source in pixels. A high crop score cannot localize an edit.",
                    9,
                    MUTED,
                    gap=6,
                )
            )
            fields(
                [
                    (box["type"], f"{box['box']}   /   artificial score {box['score']:.2%}")
                    for box in visual["regions"]
                ]
                or [("Crops", "No additional regions")]
            )
            subtitle("What influenced the result")
            story.append(p(e["method"], 9))
            if e.get("source_note"):
                story.append(p(e["source_note"], 9, MUTED, gap=8))
    section(
        "02   /   Decision",
        "Model comparison",
        "Scores describe visual patterns. Signed creation records are evaluated separately.",
    )
    model_rows = [
        [
            p(s, 8, "#FFFFFF", True)
            for s in ("Classifier", "Signal" if a else "Fake score", "Interpretation")
        ]
    ]
    for model in e["models"] + [
        {"title": "Visual score", "score": d["components"]["fake"], "detail": d["model"]}
    ]:
        model_rows.append(
            [
                p(model["title"], 8.5, bold=True),
                p(f"{model['score']:.2%}", 10, TEAL, True),
                p(model["detail"], 8.5, MUTED),
            ]
        )
    story.append(table(model_rows, [125, 70, 305], header=True, pad=4))
    if not visual:
        subtitle("How the score was selected")
        story.append(p(e["method"], 9.5))
    subtitle("Scope and limitations")
    points(r["explanation"]["analysis"][2:4] if visual else r["explanation"]["analysis"])
    if visual and visual.get("terms"):
        section("02B   /   Model calculation", "How the generation score was built", e["calculation"])
        rows = [
            [
                p(name, 8, "#FFFFFF", True)
                for name in ("Input", "Score", "Log odds", "Weight", "Contribution")
            ]
        ]
        for item in visual["terms"]:
            rows.append(
                [
                    p(item["name"], 9, bold=True),
                    p(f"{item['value']:.2%}"),
                    *[
                        p(f"{item[k]:+.4f}", 9, TEAL, k == "contribution")
                        for k in ("log_odds", "weight", "contribution")
                    ],
                ]
            )
        story.append(table(rows, [115, 75, 85, 90, 135], header=True))
        total = visual["intercept"] + sum(x["contribution"] for x in visual["terms"])
        story.extend(
            [
                Spacer(1, 8),
                p(
                    f"Intercept {visual['intercept']:+.4f}     /     Sum {total:+.4f}     /     Generation {visual['generation_score']:.2%}",
                    10,
                    TEAL,
                    True,
                    6,
                ),
                p(
                    "A portrait check, when applicable, can raise the overall score. Any account calibration comes afterward. A verified AI declaration is evaluated independently.",
                    9,
                    MUTED,
                ),
            ]
        )
        if a:
            portrait = visual["portrait_score"]
            edit = "Not applied" if portrait is None else f"{portrait:.3%}"
            previous = visual.get("previous_score")
            fields(
                [
                    (
                        "Generation",
                        f"Logistic output {visual['uncalibrated']:.3%}    /    {visual['calibration_method']}    /    {visual['generation_score']:.3%}",
                    ),
                    ("Portrait adjustment", edit),
                    (
                        "Visual blend",
                        f"Before account calibration {visual['baseline']:.3%}    /    Final {visual['score']:.3%}",
                    ),
                    (
                        "V2 comparison",
                        f"{previous:.3%} synthetic or edited    /    {'V2 abstained' if visual.get('previous_review') else 'V2 decided'}"
                        if previous is not None
                        else "Unavailable",
                    ),
                ]
            )
            section(
                "02C   /   Reproducibility",
                "Model versions",
                "A SHA-256 digest identifies the model file used. It does not measure performance.",
            )
            if curve := visual.get("calibration_curve"):
                subtitle("Isotonic calibration")
                story.append(
                    p(
                        "The fitted curve maps the raw logistic score to observed generation frequencies in a separate calibration sample. It preserves order. Interpolate linearly between neighboring points and use the closest endpoint outside the range. A flat segment gives several inputs the same score.",
                        8.5,
                        MUTED,
                        gap=6,
                    )
                )
                points_list = [
                    p(f"{x:.4f}  →  {y:.4f}", 8) for x, y in zip(curve["x"], curve["y"], strict=True)
                ]
                points_list += [""] * (-len(points_list) % 4)
                story.append(
                    table([points_list[i : i + 4] for i in range(0, len(points_list), 4)], [125] * 4, pad=4)
                )
            subtitle("Selection on validation data")
            story.append(
                p(
                    "The selected generation blend used "
                    + e.get("selected", "the saved policy")
                    + ". The comparison below averages Brier error across sources and classes. Lower values indicate a better score fit on the validation sample.",
                    8.5,
                    MUTED,
                    gap=6,
                )
            )
            if e.get("residual_comparison"):
                fields([(q["model"], f"{q['macro_brier']:.4f}") for q in e["residual_comparison"]])
        else:
            subtitle("Model versions")
        fields([(v["repo"], "SHA-256  " + v["sha256"]) for v in visual["checkpoints"].values()])
    subtitle("Processing record")
    fields(
        [
            ("Checkpoint", ai["model"]),
            ("Architecture", ai["architecture"]),
            (
                "Runtime",
                f"{ai['device'].upper()}   /   {m['analysis_ms']:,} ms   /   policy v{d['version']}",
            ),
            ("Classifier input", "Oriented RGB. SigLIP uses 224 × 224 px."),
            ("Encoder fingerprint", r["specialists"]["encoder"] or "Unavailable"),
        ]
    )

    crop = ", ".join(map(str, r["forensic_crop"]))
    section(
        "03   /   Visual evidence",
        "Inspection views",
        f"Recompression and residuals use the encoded crop [{crop}] in pixels, before orientation. "
        "The model and face detector use the oriented frame. Brightness scales vary by view.",
    )
    cards = []
    for item in e["maps"]:
        if item["key"] == "original":
            continue
        cards.append(
            [
                picture(images[item["key"]], 218, 176),
                Spacer(1, 7),
                p(item["title"], 10, NAVY, True, 3),
                p(item["detail"], 8.5, MUTED),
            ]
        )
    if len(cards) % 2:
        cards.append("")
    story.append(table([cards[i : i + 2] for i in range(0, len(cards), 2)], [250, 250], pad=10))
    story.extend(
        [
            Spacer(1, 10),
            p(
                "The cover shows a reduced preview. Views appear only when the detector or measurement returned usable data.",
                8.5,
                MUTED,
            ),
        ]
    )

    for index, groups in enumerate((e["measurements"][:3], e["measurements"][3:])):
        section(
            ("04   /   File structure", "05   /   Image structure")[index],
            ("Compression and residuals", "Texture, focus and light")[index],
            "These measurements describe visible properties of the native crop. They carry no weight in the decision. "
            "A missing value means the file format, size or signal did not support the calculation.",
        )
        for group in groups:
            subtitle(group["name"])
            story.append(
                table(
                    [
                        [
                            p(v["title"], 8.5, INK, True),
                            p(v["value"], 8.5, TEAL, True),
                            p(v["detail"], 8.3, MUTED),
                        ]
                        for v in group["readings"]
                    ],
                    [114, 84, 302],
                    pad=6,
                )
            )
        if index:
            subtitle("Face detection")
            count = faces["faces_detected"]
            story.append(
                p(
                    "The face detector was unavailable."
                    if count is None
                    else f"InsightFace located {count} {'face' if count == 1 else 'faces'} on a {faces['coordinate_size'][0]} × {faces['coordinate_size'][1]} px grid. "
                    "A missed face or an empty scene does not count against authenticity.",
                    9.5,
                )
            )
            story.extend([Spacer(1, 8), p(e["face_note"], 9, MUTED)])

    for index, face in enumerate(faces["faces"], 1):
        box = ", ".join(f"{v:.1f}" for v in face["bbox"])
        section(
            "06   /   Face analysis",
            f"Face {index} of {len(faces['faces'])}",
            f"Location score {face['confidence']:.2%}    /    Box [{box}] px, from top left to bottom right.",
        )
        values = face["readings"]
        cells = [[p(v["title"], 8.5, MUTED), p(v["value"], 8.5, INK, True)] for v in values]
        if len(cells) % 2:
            cells.append(["", ""])
        if cells:
            story.append(
                table([cells[i] + cells[i + 1] for i in range(0, len(cells), 2)], [141, 109] * 2, pad=6)
            )
        marks = face["landmarks"]["landmarks"]
        subtitle(f"Landmark coordinates   /   {len(marks)} points")
        story.append(
            p(
                "Each numbered pair is an x and y position in pixels measured from the top-left corner of the oriented grid. Values are rounded for print.",
                9,
                MUTED,
                gap=8,
            )
        )
        if marks:
            coords = [p(f"{i:03d}   ({x:.1f}, {y:.1f})", 7.6, INK) for i, (x, y) in enumerate(marks, 1)]
            coords.extend([""] * (-len(coords) % 4))
            story.append(table([coords[i : i + 4] for i in range(0, len(coords), 4)], [125] * 4, pad=1.7))

    if e["benchmarks"]:
        section("07   /   Evaluation", "Held-out performance", e["benchmark_note"])
        if e.get("caution"):
            story.append(p(e["caution"], 9, "#905100", True))
        variants = list(dict.fromkeys(b["variant"] for b in e["benchmarks"]))
        for variant in variants:
            if variant == "Stress tests":
                continue
            subtitle("Original files" if variant == "Original" else "Resized and JPEG recompressed")
            rows = [
                [
                    p(s, 7.6, "#FFFFFF", True)
                    for s in (
                        "Cohort",
                        "Files",
                        "V2" if a else "Base",
                        "V3" if a else "Routed",
                        "Review",
                        "Correct",
                        "Flags",
                        "Misses",
                    )
                ]
            ]
            for b in e["benchmarks"]:
                if b["variant"] == variant:
                    values = [
                        b["name"],
                        b["n"],
                        f"{b['reference']:.1%}",
                        f"{b['routed']:.1%}",
                        b["reviews"],
                        b["correct"],
                        b["false_flags"],
                        b["misses"],
                    ]
                    rows.append(
                        [p(val, 8, TEAL if j == 3 else INK, j in (0, 3)) for j, val in enumerate(values)]
                    )
            story.append(table(rows, [116, 39, 54, 55, 60, 62, 52, 62], header=True, pad=6))
        subtitle("How to read the table")
        points(
            [
                "V2 and V3 show binary accuracy on all files at the 50% cutoff before the review rule."
                if a
                else "Base and Routed show binary accuracy across all files at a 50% threshold before review. Base uses the original classifier. Routed uses the reported visual policy.",
                "Review counts inconclusive results. The remaining three columns count only automatic decisions. Flags are genuine images called fake. Misses are fake images called real.",
                "Recompressed copies repeat the original test files. Similar subjects and shared generators can still make this test easier than real-world use.",
            ]
        )
        section("08   /   Evaluation", "Detection metrics", e["metrics_note"])
        for variant in variants:
            subtitle(variant)
            rows = [
                [
                    p(s, 7.6, "#FFFFFF", True)
                    for s in ("Cohort", "Precision", "Recall", "Specificity", "F1", "AUC")
                ]
            ]
            for b in e["benchmarks"]:
                if b["variant"] != variant:
                    continue
                metrics = b["metrics"]
                rows.append(
                    [p(b["name"], 8, INK, True)]
                    + [
                        p(f"{metrics[key]:.1%}", 8, INK)
                        for key in ("precision", "recall", "specificity", "f1", "roc_auc")
                    ]
                )
            story.append(table(rows, [130, 83, 67, 92, 60, 68], header=True, pad=4))
        if "Stress tests" in variants:
            story.extend([Spacer(1, 8), p(e["stress_note"], 8.5, MUTED, gap=5)])
            for b in e["benchmarks"]:
                if b["variant"] == "Stress tests":
                    story.append(
                        p(
                            f"{b['name']}    /    Binary accuracy {b['routed']:.1%} over {b['n']} files. "
                            f"{b['reviews']} for review, {b['correct']} correct, {b['false_flags']} false flags and "
                            f"{b['misses']} missed edits or generations.",
                            8.5,
                            gap=4,
                        )
                    )
        story.extend(
            [
                Spacer(1, 8),
                p(
                    "Metrics use all images before review at the 50% cutoff except AUC, which uses the continuous scores.",
                    8.5,
                    MUTED,
                ),
            ]
        )
    if groups := e.get("phone_tests"):
        section(
            "08B   /   Evaluation",
            "Camera controls and calibration",
            "These sets contain photos only. A flag is a false alarm. The counts cannot measure success on generated images. Device names describe the public data.",
        )
        rows = [
            [
                p(k, 8, "#FFFFFF", True)
                for k in ("Sample", "Version", "Files", "Accepted", "Review", "Flagged")
            ]
        ]
        names = {"phone_test": "SCIMD phones", "flower": "Flower set A", "camera_test": "LICAM low light"}

        def camera_row(name, version, item):
            c = item["counts"]
            rows.append(
                [
                    p(v, 8, TEAL if j == 1 else INK, j in (0, 1))
                    for j, v in enumerate(
                        (
                            name,
                            version,
                            item["n"],
                            c.get("photo_accepted", 0),
                            c.get("photo_review", 0),
                            c.get("photo_flagged", 0),
                        )
                    )
                ]
            )

        for key, pair in groups.items():
            for version, data in pair.items():
                camera_row(names[key], version.upper(), data)
        for name, data in e["device_tests"].items():
            camera_row(name, "V3", data)
        story.append(table(rows, [153, 62, 55, 84, 70, 76], header=True, pad=5))
        story.extend(
            [
                Spacer(1, 8),
                p(
                    "The four device rows break down SCIMD, resized to 224 px. The flower set is narrow. LICAM includes related crops of iPhone 15 Pro scenes. These are limited tests. No row establishes general accuracy on iPhones.",
                    8.5,
                    MUTED,
                ),
            ]
        )
        subtitle("Score reliability")
        story.append(
            p(
                "Brier is the mean squared error against the labels. Expected calibration error (ECE) averages the absolute gap between scores and observed frequencies across ten bands, weighted by their size. Lower is better for both. Coverage is the share given automatic decisions.",
                8.5,
                MUTED,
                gap=7,
            )
        )
        rows = [
            [p(k, 8, "#FFFFFF", True) for k in ("Sample", "Version of file", "Brier", "ECE", "Coverage")]
        ]
        for b in e["benchmarks"]:
            rows.append(
                [
                    p(k, 8)
                    for k in (
                        b["name"],
                        b["variant"],
                        f"{b['brier']:.4f}",
                        f"{b['ece']:.4f}",
                        f"{1 - b['reviews'] / b['n']:.1%}",
                    )
                ]
            )
        story.append(table(rows, [135, 125, 75, 75, 90], header=True, pad=5))
    if any((r.get("previous"), r.get("reviewed_copy"), payload.get("feedback"), r.get("calibration"))):
        section(
            "09   /   Audit",
            "Review and earlier results",
            "Review notes are separate from the original prediction. A user correction alone does not change the model.",
        )
        if prior := r.get("previous"):
            subtitle("Earlier analysis")
            fields(
                [
                    ("Result", f"#{prior['detection_id']}  /  {prior['prediction']}  /  {prior['model']}"),
                    (
                        "File match",
                        "SHA-256 confirmed" if prior["hash_checked"] else "Legacy file without saved hash",
                    ),
                ]
            )
        if saved := r.get("reviewed_copy"):
            subtitle("Reviewed identical copy")
            fields([("Label", saved["label"]), ("Reported tool", saved["source"] or "Unknown")])
        if fb := payload.get("feedback"):
            subtitle("Feedback at export")
            fields(
                [
                    ("Review", fb["state"]),
                    ("Label", fb["label"]),
                    ("Reported tool", fb["source"] or "Unknown"),
                    ("Note", fb["note"] or "None"),
                    ("Learning opt-in", "Yes" if fb["consent"] else "No"),
                    ("Updated", fb["updated"]),
                ]
            )
        if cal := r.get("calibration"):
            subtitle("Account calibration")
            fields(
                [
                    ("Version", cal["id"]),
                    ("Train and holdout", f"{cal['train']} and {cal['holdout']} files"),
                    (
                        "Mean squared error",
                        f"{cal['before']['brier']:.4f} before, {cal['after']['brier']:.4f} after",
                    ),
                ]
            )
    doc.build(story, onFirstPage=banner, onLaterPages=banner)
    return out.getvalue()
