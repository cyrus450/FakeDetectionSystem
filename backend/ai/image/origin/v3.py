"""V3 keeps estimated generation, facial editing and provenance distinct."""

from .policy import dominant, linear, logit


def combine(r, cfg, raw, terms, adjustment=None):
    gen = raw
    if cal := cfg.get("isotonic"):
        from bisect import bisect_left

        x, y = cal["x"], cal["y"]
        i = bisect_left(x, gen)
        gen = (
            y[0]
            if i == 0
            else y[-1]
            if i == len(x)
            else y[i - 1] + (y[i] - y[i - 1]) * (gen - x[i - 1]) / (x[i] - x[i - 1])
        )
    edit = None
    if dominant(r["heights"]) and r.get("portrait") is not None:
        edit = linear([max(-6, min(6, logit(r["portrait"])))], cfg["face_model"])
    # Soft union of two distinct risks. It is a decision score, not a joint probability.
    base = gen + (1 - gen) * (edit or 0)
    score = linear([logit(base)], adjustment) if adjustment else base
    flags = []
    t = cfg["threshold"]
    if max(score, 1 - score) < t:
        flags.append(f"Neither visual class reached the {t:.0%} decision threshold.")
    if r["swin"] >= 0.8 and r["guard"] <= 0.15 and r["tile_mean"] >= 0.7:
        flags.append(
            "SwinV2 and native crops suggest generation while the full-frame Guard check strongly disagrees."
        )
    elif score < 0.5 and r["swin"] >= 0.9:
        flags.append("A strong generation signal conflicts with the combined photographic estimate.")
    elif score < 0.5 and r["guard"] >= 0.9 and r["generation"] >= 0.8:
        flags.append("Guard and the generation specialist contradict the photographic estimate.")
    # Keep a prior synthetic decision from becoming an automatic photo verdict.
    # A disagreement can request review only. It never changes a fitted score.
    previous = None
    previous_review = False
    if guard := cfg.get("legacy_guard"):
        from .policy import assess

        prev = assess(r, guard)
        previous = prev["score"]
        previous_review = bool(prev["flags"])
        if score <= 1 - t and not prev["flags"] and previous >= 0.5:
            flags.append(
                "V2 issued an automatic synthetic or edited verdict. The current blend favors a photo, so independent review is needed."
            )
        elif prev["flags"] and cfg.get("corroboration_limit", 1) <= score <= 1 - t:
            flags.append(
                "V2 withheld a decision. The current photo estimate falls short of the additional check fitted on disputed validation examples."
            )
    if adjustment and (base >= 0.5) != (score >= 0.5):
        flags.append("The reviewed account calibration reverses the base estimate.")
    return dict(
        previous_score=previous,
        previous_review=previous_review,
        corroboration_limit=cfg.get("corroboration_limit"),
        calibration_curve=cfg.get("isotonic"),
        forensic=r["forensic"],
        generation_score=gen,
        uncalibrated=raw,
        portrait_score=edit,
        terms=terms,
        intercept=cfg["model"]["bias"],
        baseline=base,
        score=score,
        flags=flags,
        calibration_method=cfg["calibration"],
        portrait_model=cfg["face_model"],
    )


def interpret(report):
    v, d, o = report["visual_analysis"], report["decision"], report["origin"]
    tags = o["tags"]
    camera = " ".join(dict.fromkeys(x for x in [tags.get("Make"), tags.get("Camera")] if x))
    signed = o.get("kind")
    hint = tags.get("XMP source hint")
    action = tags.get("Editing credit")
    ai_edit = action or hint == "compositeWithTrainedAlgorithmicMedia"
    edited = tags.get("Editor")
    threshold = d["review_below"]
    g, e = v["generation_score"], v["portrait_score"]
    partial = o.get("composite", False)
    face = (
        "Not assessed"
        if e is None
        else "Strong editing signal"
        if e >= threshold
        else "Weak editing signal"
        if e <= 1 - threshold
        else "Uncertain"
    )
    tool = o.get("agent") or o.get("issuer") or v["source"].get("estimate")
    if signed == "generated":
        kind, label = "generated", "AI-generated origin"
        summary = "The trusted creation history explicitly declares AI generation. The visual scores are shown separately."
    elif signed == "edited":
        kind, label = (
            ("partial", "Partially synthetic image") if partial else ("ai_edited", "AI-assisted edit")
        )
        summary = "A trusted record declares the use of AI-generated material in an edit. It does not identify every altered pixel."
    elif d["prediction"] == "Inconclusive":
        kind, label = "review", "Needs review"
        context = []
        if camera:
            context.append(f"Unsigned camera fields list {camera}.")
        if action:
            context.append(
                f"An editing credit mentions {action}. A local edit can coexist with a camera original."
            )
        elif ai_edit:
            context.append("An unsigned field suggests AI-assisted editing.")
        summary = " ".join([*context, *d["review_reasons"]])
    elif d["prediction"] == "Fake":
        if e is not None and e >= threshold and g < 0.5:
            kind, label = "facial_edit", "Possible facial manipulation"
            summary = "The portrait specialist found patterns associated with facial editing. A full-frame generation signal is weaker."
        elif g >= threshold:
            kind, label = "generated", "Likely AI-generated"
            summary = "The whole-image generation estimate passed the decision threshold. This estimate does not identify the creator."
        else:
            kind, label = "synthetic_or_edited", "Possible synthetic content"
            summary = (
                "Combined visual evidence warrants caution. The type of manipulation remains uncertain."
            )
    elif ai_edit:
        kind, label = "ai_edited", "Photo with possible AI edits"
        summary = "The pixels favor a photographic origin. Unsigned metadata suggests AI-assisted editing. It cannot show what was changed."
    elif edited:
        kind, label = "conventional", "Photo with editing history"
        summary = "Visual evidence favors a photo. The file names an editing tool. The type of edit is unverified."
    else:
        kind, label = "photograph", "Likely camera photograph"
        summary = "The image looks photographic to the visual models. This does not prove an untouched original or verify the scene."
    generation = (
        "Declared AI generation"
        if signed == "generated"
        else (
            "Uncertain"
            if d["visual_prediction"] == "Inconclusive" or (1 - threshold < g < threshold)
            else "Likely generated"
            if g >= threshold
            else "Likely photographic"
        )
    )
    edit_label = (
        "Declared AI edit"
        if signed == "edited"
        else "AI edit indicated"
        if ai_edit
        else "Editor listed"
        if edited
        else "No edit declared"
    )
    if signed == "generated":
        edit_label = "See signed history"
    if not signed and d["prediction"] == "Real" and hint == "trainedAlgorithmicMedia":
        d.update(prediction="Inconclusive", manual_review=True)
        kind, label = "review", "Needs review"
        summary = "An unsigned AI creation tag conflicts with the visual estimate. Obtain the original before relying on it."
        d["review_reasons"].append(summary)
    d.update(label=label, category=kind, summary=summary)
    report["assessment"] = dict(
        origin=generation,
        camera=camera or None,
        edits=edit_label,
        face=face,
        tool=tool or None,
        edit_tool=action or edited or None,
        scope="signed" if signed else "visual",
        signals=tags,
        source_status="Signed" if signed else "Visual estimate" if tool else "Unknown",
        limitations="An image can start as a photograph and later receive AI edits. Camera fields and editor credits are unsigned. Missing fields have no vote.",
    )
