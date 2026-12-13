"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BadgeCheck,
  ArrowLeft,
  ArrowRight,
  ChartColumn,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  Download,
  FileJson,
  Fingerprint,
  Images,
  Layers3,
  LoaderCircle,
  Maximize2,
  Plus,
  ScanFace,
  ScanLine,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  X,
} from "lucide-react";
import api, { getApiErrorMessage } from "@/lib/api";
import type {
  DetectionResponse,
  ImageAnalysisReport as Report,
} from "@/services/upload.service";
import s from "./image.module.css";
import ui from "./origin.module.css";
import { CameraTests, Capture, Findings, RegionScan } from "./image-v3";
import { Origin, FeedbackForm } from "./image-origin";

const pct = (n: number) => `${(n * 100).toFixed(2)}%`;
const sections = [
  ["Origin", BadgeCheck],
  ["Decision", Layers3],
  ["Visual evidence", Images],
  ["Regions", ScanLine],
  ["Measurements", SlidersHorizontal],
  ["Faces", ScanFace],
  ["Evaluation", ChartColumn],
  ["File details", Fingerprint],
] as const;
type Section = (typeof sections)[number][0];

function EvidenceImage({ src, alt }: { src: string; alt: string }) {
  // Embedded preview bytes stay in the authenticated browser.
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={src} alt={alt} />;
}

function Decision({ report: r }: { report: Report }) {
  const { models, method } = r.evidence;
  const { task, components } = r.decision;
  const disagrees = r.ai_detector.scores.fake >= 0.5 !== components.fake >= 0.5;
  return (
    <div className={s.split}>
      <section className={s.panel}>
        <h2>Model comparison</h2>
        <p>
          Each bar shows visual support for generation or editing. Signed
          records are checked separately.
        </p>
        <div className={s.models}>
          {[
            ...models,
            {
              title: "Combined visual score",
              score: components.fake,
              detail: r.decision.model,
            },
          ].map((model, i) => (
            <div key={model.title}>
              <div className={s.row}>
                <h3>{model.title}</h3>
                <strong>{pct(model.score)}</strong>
              </div>
              <div className={s.meter}>
                <span style={{ width: pct(model.score) }} />
              </div>
              <p>{model.detail}</p>
              {i === models.length && disagrees && task !== "fallback" && (
                <p className={s.alert}>
                  The reference classifier favors a different class. Verify the
                  source before relying on this result.
                </p>
              )}
            </div>
          ))}
        </div>
        <details>
          <summary>How the score was selected</summary>
          <p>{method}</p>
        </details>
      </section>
      <aside className={s.panel}>
        <h2>How to interpret this result</h2>
        <p>{r.decision.route}</p>
        {r.visual_analysis?.terms && (
          <details>
            <summary>Generation score calculation</summary>
            <p>{r.evidence.calculation}</p>
            <dl className={ui.values}>
              {r.visual_analysis.terms.map((x) => (
                <div key={x.name}>
                  <dt>{x.name}</dt>
                  <dd>
                    {x.log_odds.toFixed(3)} × {x.weight.toFixed(3)} ={" "}
                    {x.contribution.toFixed(3)}
                  </dd>
                </div>
              ))}
              <div>
                <dt>Intercept</dt>
                <dd>{r.visual_analysis.intercept.toFixed(4)}</dd>
              </div>
              {r.assessment && (
                <div>
                  <dt>Selected calibration</dt>
                  <dd>{r.visual_analysis.calibration_method}</dd>
                </div>
              )}
              <div>
                <dt>Generation score</dt>
                <dd>{pct(r.visual_analysis.generation_score)}</dd>
              </div>
              {r.visual_analysis.baseline != null && (
                <div>
                  <dt>Before account calibration</dt>
                  <dd>{pct(r.visual_analysis.baseline)}</dd>
                </div>
              )}
              {r.visual_analysis.previous_score != null && (
                <div>
                  <dt>
                    V2 comparison ·{" "}
                    {r.visual_analysis.previous_review ? "review" : "decided"}
                  </dt>
                  <dd>
                    {pct(r.visual_analysis.previous_score)} synthetic or edited
                  </dd>
                </div>
              )}
            </dl>
            {r.visual_analysis.calibration_curve && (
              <p>
                Isotonic calibration preserves the ordering of raw scores while
                matching observed frequencies in a separate sample. The fitted
                curve appears in the PDF and JSON.
              </p>
            )}
          </details>
        )}
        <p className={s.note}>{r.explanation.analysis[2]}</p>
        {task === "generation" && r.evidence.caution && (
          <p className={s.alert}>{r.evidence.caution}</p>
        )}
        <h3 className={s.subheading}>
          <ClipboardCheck size={18} /> Verification steps
        </h3>
        <ol className={s.list}>
          {r.professional_report.recommendation.map((t, i) => (
            <li key={t}>
              <b>0{i + 1}</b>
              {t}
            </li>
          ))}
        </ol>
        <details>
          <summary>What this check cannot confirm</summary>
          {r.explanation.analysis.slice(1).map((t) => (
            <p key={t}>{t}</p>
          ))}
        </details>
      </aside>
    </div>
  );
}

function Gallery({ report: r }: { report: Report }) {
  const { maps } = r.evidence;
  const [selected, setSelected] = useState(maps.length > 1 ? 1 : 0);
  const [zoom, setZoom] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const item = maps[selected];
  const src = r.visuals.files[item.key];
  function step(dir: number) {
    setSelected((i) => (i + dir + maps.length) % maps.length);
    setZoom(false);
  }
  return (
    <section className={s.panel}>
      <div className={s.row}>
        <h2>Visual evidence</h2>
        <small>
          {selected + 1} of {maps.length}
        </small>
      </div>
      <div className={s.gallery}>
        <figure>
          <button
            onClick={() => dialog.current?.showModal()}
            aria-label="Expand evidence"
            className={s.stage}
          >
            <EvidenceImage src={src} alt={item.title} />
            <span>
              <Maximize2 size={18} />
            </span>
          </button>
          <figcaption>
            <h3>{item.title}</h3>
            <p>{item.detail}</p>
          </figcaption>
        </figure>
        <div className={s.thumbs}>
          {maps.map((map, i) => (
            <button
              key={map.key}
              onClick={() => setSelected(i)}
              aria-pressed={selected === i}
            >
              <EvidenceImage src={r.visuals.files[map.key]} alt="" />
              {map.title}
              <ChevronRight size={16} />
            </button>
          ))}
          <p>
            Residual and recompression views use the native crop before EXIF
            rotation. Each view has its own brightness scale.
          </p>
        </div>
      </div>
      <dialog
        className={s.dialog}
        ref={dialog}
        aria-label="Expanded evidence"
        onKeyDown={(ev) => {
          if (ev.key === "ArrowLeft") step(-1);
          if (ev.key === "ArrowRight") step(1);
        }}
      >
        <div className={s.row}>
          <h3>{item.title}</h3>
          <button
            aria-label="Close evidence"
            className={s.secondary}
            onClick={() => dialog.current?.close()}
          >
            <X size={17} />
          </button>
        </div>
        <div className={s.zoom} data-zoom={zoom}>
          <EvidenceImage src={src} alt={item.title} />
        </div>
        <div className={s.actions}>
          <button
            className={s.secondary}
            onClick={() => step(-1)}
            aria-label="Previous view"
          >
            <ArrowLeft size={16} />
          </button>
          <button className={s.secondary} onClick={() => setZoom((z) => !z)}>
            {zoom ? "Fit preview" : "Zoom 2×"}
          </button>
          <button
            className={s.secondary}
            onClick={() => step(1)}
            aria-label="Next view"
          >
            <ArrowRight size={16} />
          </button>
        </div>
        <p>{item.detail}</p>
      </dialog>
    </section>
  );
}

function Measurements({ report: r }: { report: Report }) {
  const [x, y, right, bottom] = r.forensic_crop;
  return (
    <section className={s.panel}>
      <h2>Forensic measurements</h2>
      <p>
        These values describe a {right - x} × {bottom - y} px crop starting at (
        {x}, {y}) on the original pixel grid. They carry no decision weight.
        Unavailable readings have insufficient detail or dimensions.
      </p>
      {r.evidence.measurements.map((group) => (
        <div key={group.name} className={s.readings}>
          <h3>{group.name}</h3>
          {group.readings.map((v) => (
            <div key={v.title}>
              <strong>{v.title}</strong>
              <b>{v.value}</b>
              <p>{v.detail}</p>
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}

function Faces({ report: r }: { report: Report }) {
  const data = r.face_analysis;
  const count = data.faces_detected;
  return (
    <section className={s.panel}>
      <h2>
        {count === null
          ? "Face detection unavailable"
          : count === 0
            ? "No faces detected"
            : `${count} face${count === 1 ? "" : "s"} detected`}
      </h2>
      <p>
        {count
          ? `InsightFace · ${data.coordinate_size?.join(" × ")} px grid. ${r.evidence.face_note}`
          : "Face location is separate from authenticity. A missing detection cannot rule out a face or establish that an image is fake."}
      </p>
      {data.faces.length > 0 && (
        <div className={s.faces}>
          <figure>
            <EvidenceImage
              src={r.visuals.files.faces}
              alt="Detected faces with landmarks"
            />
            <figcaption>
              <p>
                Teal outlines mark faces. Gold dots mark estimated landmarks.
              </p>
            </figcaption>
          </figure>
          <div>
            {data.faces.map((face, i) => (
              <details key={i} open={i === 0}>
                <summary>
                  Face {i + 1} · {pct(face.confidence)} location score
                </summary>
                <p>
                  Box from top left to bottom right [
                  {face.bbox.map((n) => n.toFixed(1)).join(", ")}] px
                </p>
                <dl className={s.stats}>
                  {face.readings.map((v) => (
                    <div key={v.title}>
                      <dt>{v.title}</dt>
                      <dd>{v.value}</dd>
                    </div>
                  ))}
                </dl>
                <details>
                  <summary>
                    {face.landmarks.num_landmarks} landmark coordinates
                  </summary>
                  <div className={s.coords}>
                    {face.landmarks.landmarks.map(([x, y], j) => (
                      <code key={j}>
                        {j + 1} · ({x.toFixed(1)}, {y.toFixed(1)})
                      </code>
                    ))}
                  </div>
                </details>
              </details>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}

function Evaluation({ report: r }: { report: Report }) {
  const { benchmarks, benchmark_note, stress_note, metrics_note } = r.evidence;
  const [advanced, setAdvanced] = useState(false);
  const columns = advanced
    ? ["Files", "Precision", "Recall", "Specificity", "F1", "AUC"]
    : [
        "Files",
        r.assessment ? "V2" : "Base",
        r.assessment ? "V3" : "Routed",
        "Review",
        "Correct",
        "False flags",
        "Misses",
      ];
  return (
    <section className={s.panel}>
      <h2>Held-out performance</h2>
      {!benchmarks.length ? (
        <p>
          No matching evaluation is available for this configuration. The class
          scores cannot be used to estimate accuracy.
        </p>
      ) : (
        <>
          <p>{benchmark_note}</p>
          {r.evidence.caution && (
            <p className={s.alert}>{r.evidence.caution}</p>
          )}
          {r.visual_analysis && (
            <div className={ui.strip}>
              {benchmarks.map((b) => (
                <div key={b.name + b.variant}>
                  <small>
                    {b.name} · {b.variant}
                  </small>
                  <br />
                  <strong>
                    {b.n - b.reviews} / {b.n}
                  </strong>{" "}
                  decided
                  <br />
                  <small>
                    {b.correct} correct · {b.misses + b.false_flags} errors
                  </small>
                </div>
              ))}
            </div>
          )}
          <div className={s.toggle}>
            <button onClick={() => setAdvanced(false)} aria-pressed={!advanced}>
              Results and errors
            </button>
            <button onClick={() => setAdvanced(true)} aria-pressed={advanced}>
              Detection metrics
            </button>
          </div>
          {advanced ? (
            <p>
              {metrics_note} These measures use scores before the review rule.
            </p>
          ) : (
            <>
              <p>
                {r.assessment
                  ? "V2 and V3 show binary accuracy before review at a 50% cutoff. After review, count correct decisions, errors and abstentions separately."
                  : "Base and Routed compare the original classifier with the visual policy before review at the 50% cutoff."}
              </p>
              <p>
                <strong>Review</strong> counts inconclusive results. The last
                three columns count only automatic decisions. False flags are
                genuine images called fake. Misses are fake images called real.
              </p>
            </>
          )}
          {[...new Set(benchmarks.map((b) => b.variant))].map((variant) => (
            <div key={variant}>
              <h3 className={s.subheading}>
                {variant === "Original"
                  ? "Original files"
                  : variant === "JPEG 80"
                    ? "Resized and JPEG recompressed"
                    : variant}
              </h3>
              {variant === "Stress tests" && <p>{stress_note}</p>}
              <div className={s.tablewrap} role="region" aria-label={variant}>
                <table>
                  <thead>
                    <tr>
                      <th>Cohort</th>
                      {columns.map((t) => (
                        <th key={t}>{t}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {benchmarks
                      .filter((b) => b.variant === variant)
                      .map((b) => {
                        const values = advanced
                          ? [
                              b.n,
                              ...[
                                b.metrics.precision,
                                b.metrics.recall,
                                b.metrics.specificity,
                                b.metrics.f1,
                                b.metrics.roc_auc,
                              ].map(pct),
                            ]
                          : [
                              b.n,
                              pct(b.reference),
                              pct(b.routed),
                              b.reviews,
                              b.correct,
                              b.false_flags,
                              b.misses,
                            ];
                        return (
                          <tr key={b.name}>
                            <th scope="row">{b.name}</th>
                            {values.map((value, i) => (
                              <td key={columns[i]} data-label={columns[i]}>
                                {value}
                              </td>
                            ))}
                          </tr>
                        );
                      })}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </>
      )}
    </section>
  );
}

function FileDetails({ report: r, id }: { report: Report; id: number }) {
  const m = r.metadata;
  const values = [
    ["Upload ID", `#${id}`],
    ["Filename", m.filename],
    ["Analyzed", new Date(m.created_at).toLocaleString()],
    ["File size", `${m.size_bytes.toLocaleString()} bytes`],
    ["Format", `${m.format} · ${m.color_mode}`],
    ["Encoded dimensions", `${m.width} × ${m.height} px`],
    ["EXIF", m.exif_present ? "Present" : "Absent"],
    ["Orientation applied", m.orientation],
    ["Source SHA-256", m.sha256],
    ["Detector", r.decision.model],
    ["Reference checkpoint", r.ai_detector.model],
    ["Architecture", r.ai_detector.architecture],
    ["Encoder fingerprint", r.specialists.encoder ?? "Unavailable"],
    [
      "Input",
      r.visual_analysis
        ? "Oriented RGB · SigLIP and Guard 224 px · SwinV2 256 px"
        : "Oriented RGB · 224 × 224 px",
    ],
    ["Runtime", `${r.ai_detector.device.toUpperCase()} · ${m.analysis_ms} ms`],
    [
      "Decision policy",
      `v${r.decision.version} · review below ${pct(r.decision.review_below)}`,
    ],
  ];
  return (
    <section className={s.panel}>
      <h2>Source and processing record</h2>
      <p>
        The SHA-256 digest identifies the uploaded bytes. Metadata may change
        during sharing or editing. Its presence or absence carries no decision
        weight.
      </p>
      <dl className={s.metadata}>
        {values.map(([k, v]) => (
          <div key={k}>
            <dt>{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function ImageReport({
  result,
  report: r,
  onReset,
}: {
  result: DetectionResponse;
  report: Report;
  onReset?: () => void;
}) {
  const [section, setSection] = useState<Section>(
    r.origin ? "Origin" : "Decision",
  );
  const article = useRef<HTMLElement>(null);
  useEffect(() => {
    article.current?.scrollIntoView({ behavior: "instant", block: "start" });
  }, [result.detection_id]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { metadata: m, decision: d } = r;
  const Icon =
    d.basis === "signed"
      ? BadgeCheck
      : d.manual_review
        ? CircleHelp
        : result.prediction === "Fake"
          ? ShieldAlert
          : ShieldCheck;
  async function download(type: "pdf" | "json") {
    setBusy(true);
    setError("");
    try {
      const blob = (
        await api.get<Blob>(
          `/detect/image/${result.detection_id}/report.${type}`,
          { responseType: "blob" },
        )
      ).data;
      const anchor = document.createElement("a");
      anchor.href = URL.createObjectURL(blob);
      anchor.download = `image-analysis-${result.detection_id}.${type}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      setTimeout(() => URL.revokeObjectURL(anchor.href), 30000);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }
  return (
    <article
      ref={article}
      className={s.workspace}
      aria-label="Image analysis report"
    >
      <header className={s.heading}>
        <div>
          <Link href="/history" className={s.eyebrow}>
            <ArrowLeft size={14} /> History / Report #{result.detection_id}
          </Link>
          <h1>Image report</h1>
        </div>
        <div className={s.actions}>
          {onReset ? (
            <button className={s.secondary} onClick={onReset}>
              <Plus size={16} />
              New image
            </button>
          ) : (
            <Link className={s.secondary} href="/upload/image">
              <Plus size={16} />
              New image
            </Link>
          )}
          <button
            className={s.secondary}
            onClick={() => download("json")}
            disabled={busy}
          >
            <FileJson size={16} />
            JSON
          </button>
          <button
            className={s.primary}
            onClick={() => download("pdf")}
            disabled={busy}
          >
            {busy ? (
              <LoaderCircle className={s.spin} size={17} />
            ) : (
              <Download size={17} />
            )}
            Download PDF
          </button>
        </div>
      </header>
      {error && (
        <p className={s.error} role="alert">
          {error}
        </p>
      )}
      <section className={s.hero} aria-label="Analysis result">
        <figure>
          <div className={s.preview}>
            <EvidenceImage src={r.visuals.files.original} alt={m.filename} />
          </div>
          <figcaption>
            <strong title={m.filename}>{m.filename}</strong>
            <small>
              {m.format} · {m.width} × {m.height} px ·{" "}
              {(m.size_bytes / 1024).toFixed(1)} KiB
            </small>
          </figcaption>
        </figure>
        <div
          className={s.outcome}
          data-state={d.basis === "signed" ? "signed" : result.prediction}
        >
          <div className={s.row}>
            <span className={s.status}>
              <Icon size={16} />{" "}
              {d.basis === "signed"
                ? "Verified AI declaration"
                : d.manual_review
                  ? "Manual review"
                  : "Visual estimate"}
            </span>
            <small>
              {new Date(m.created_at).toLocaleDateString(undefined, {
                day: "numeric",
                month: "short",
                year: "numeric",
              })}
            </small>
          </div>
          <h2 aria-live="polite">{d.label || result.prediction}</h2>
          <p>{r.explanation.summary}</p>
          {d.basis === "signed" ? (
            <>
              <span className={ui.tag}>
                <BadgeCheck size={16} />
                {r.origin?.issuer || "Trusted signer"} · C2PA
              </span>
              <p>
                Visual check alone · {d.visual_prediction}. See Origin for the
                signed record and model disagreements.
              </p>
            </>
          ) : (
            <div className={s.balance}>
              <div className={s.row}>
                <strong>
                  {r.assessment ? "Photo" : "Real"}{" "}
                  <span>{pct(d.components.real)}</span>
                </strong>
                <strong>
                  {r.assessment ? "Synthetic or edited" : "Fake"}{" "}
                  <span>{pct(d.components.fake)}</span>
                </strong>
              </div>
              <div className={s.track}>
                <i style={{ width: pct(d.components.real) }} />
                <i style={{ width: pct(d.components.fake) }} />
              </div>
              <p>
                Class scores show model preference. Scores below{" "}
                {Math.round(d.review_below * 100)}% for both classes require
                review.
              </p>
            </div>
          )}
          <div className={s.modelTag}>
            <ScanLine size={16} /> {d.model} <span>·</span>{" "}
            {(m.analysis_ms / 1000).toFixed(2)} s
          </div>
        </div>
      </section>
      <Findings report={r} />
      {(r.previous || r.reviewed_copy || r.calibration) && (
        <section className={ui.strip}>
          <div>
            {r.previous && (
              <p>
                Earlier result #{r.previous.detection_id} ·{" "}
                {r.previous.prediction} · {r.previous.model} ·{" "}
                {r.previous.hash_checked
                  ? "File hash matched"
                  : "Legacy upload with no saved hash"}
              </p>
            )}
            {r.reviewed_copy && (
              <p>
                Reviewed identical copy #{r.reviewed_copy.detection_id} ·{" "}
                {r.reviewed_copy.label} {r.reviewed_copy.source} · Separate from
                model scores
              </p>
            )}
            {r.calibration && (
              <p>
                Account calibration #{r.calibration.id} ·{" "}
                {r.calibration.holdout} holdout files · Mean squared error{" "}
                {r.calibration.before.brier.toFixed(3)} →{" "}
                {r.calibration.after.brier.toFixed(3)}
              </p>
            )}
          </div>
          <Link href="/upload/image/review" className={s.link}>
            Review history
          </Link>
        </section>
      )}
      <FeedbackForm key={result.detection_id} id={result.detection_id} />
      <div className={s.content}>
        <nav className={s.sections} aria-label="Report sections">
          {sections
            .filter(
              ([name]) =>
                (name !== "Origin" || r.origin) &&
                (name !== "Regions" || r.visual_analysis?.scan),
            )
            .map(([name, Symbol]) => (
              <button
                key={name}
                aria-pressed={name === section}
                onClick={() => setSection(name)}
              >
                <Symbol size={16} />
                {name}
              </button>
            ))}
        </nav>
        {section === "Origin" && <Origin report={r} />}
        {section === "Decision" && <Decision report={r} />}
        {section === "Visual evidence" && <Gallery report={r} />}
        {section === "Regions" && <RegionScan report={r} />}
        {section === "Measurements" && (
          <>
            <Capture report={r} />
            <Measurements report={r} />
          </>
        )}
        {section === "Faces" && <Faces report={r} />}
        {section === "Evaluation" && (
          <>
            <Evaluation report={r} />
            <CameraTests report={r} />
          </>
        )}
        {section === "File details" && (
          <FileDetails report={r} id={result.upload_id} />
        )}
      </div>
    </article>
  );
}
