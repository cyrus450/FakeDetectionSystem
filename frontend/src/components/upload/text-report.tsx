"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  BookOpenText,
  ChartColumn,
  CircleHelp,
  ClipboardCheck,
  Download,
  FileJson,
  Fingerprint,
  Highlighter,
  Layers3,
  LoaderCircle,
  Plus,
  ShieldCheck,
  SlidersHorizontal,
  ScanText,
  LockKeyhole,
} from "lucide-react";
import api, { getApiErrorMessage } from "@/lib/api";
import type { DetectionResponse } from "@/services/upload.service";
import type {
  TextAnalysisReport as Report,
  TextPassage,
  EvaluationRow,
} from "@/types/text-analysis";
import s from "./image.module.css";
import t from "./text.module.css";

const pct = (v: number) => `${(100 * v).toFixed(2)}%`;
const delta = (v: number) => `${v >= 0 ? "+" : ""}${(v * 100).toFixed(2)} pp`;
const bands = { ai: "AI-leaning", human: "Human-leaning", review: "Uncertain" };
const sections = [
  ["Overview", BookOpenText],
  ["Passages", Highlighter],
  ["Writing style", SlidersHorizontal],
  ["Models", Layers3],
  ["Evaluation", ChartColumn],
  ["Source", Fingerprint],
] as const;
type Section = (typeof sections)[number][0];

function Overview({ report: r, go }: { report: Report; go: () => void }) {
  const d = r.decision;
  return (
    <div className={s.split}>
      <section className={s.panel}>
        <h2>Why this result</h2>
        <p>
          AI scores through <strong>{pct(d.low)}</strong> lean human. Scores
          from <strong>{pct(d.high)}</strong> lean AI. The middle range requires
          review.
        </p>
        <p>{r.method.rule}</p>
        <p className={s.note}>{d.effect}</p>
        <h3 className={s.subheading}>Passage map</h3>
        <div className={t.strip} aria-label="Passage score directions">
          {r.passages.map((v) => (
            <span
              data-band={v.band}
              title={`Passage ${v.id} · ${pct(v.score)} AI score`}
              style={{ flex: v.words }}
              key={v.id}
            />
          ))}
        </div>
        <div className={t.legend}>
          {(["human", "review", "ai"] as const).map((b) => (
            <span key={b} data-band={b}>
              {r.passages.filter((v) => v.band === b).length} {bands[b]}
            </span>
          ))}
        </div>
        <button className={s.link} onClick={go}>
          Read annotated text →
        </button>
      </section>
      <aside className={s.panel}>
        <h2>Before you decide</h2>
        <p>{r.limitations[0]}</p>
        {d.benchmark_note && <p className={s.alert}>{d.benchmark_note}</p>}
        <h3 className={s.subheading}>
          <ClipboardCheck size={18} />
          Verification steps
        </h3>
        <ol className={s.list}>
          {r.checks.map((v, i) => (
            <li key={v}>
              <b>0{i + 1}</b>
              {v}
            </li>
          ))}
        </ol>
        <p>{r.limitations[3]}</p>
        <details>
          <summary>Other limitations</summary>
          {r.limitations.slice(1, 3).map((v) => (
            <p key={v}>{v}</p>
          ))}
        </details>
      </aside>
    </div>
  );
}

function Reader({ report: r }: { report: Report }) {
  const [id, setId] = useState(1);
  const [sentence, setSentence] = useState<number>();
  const [filter, setFilter] = useState("all");
  const selected = r.passages[id - 1];
  const active = sentence === undefined ? null : selected.sentences[sentence];
  const passages = r.passages.filter(
    (p) => filter === "all" || p.band === filter,
  );
  function focus(p: TextPassage, i?: number) {
    setId(p.id);
    setSentence(i);
  }
  return (
    <div className={t.layout}>
      <section className={s.panel}>
        <div className={s.row}>
          <h2>Annotated text</h2>
          <select
            className={t.select}
            aria-label="Filter passages"
            value={filter}
            onChange={(ev) => {
              const next = ev.target.value;
              setFilter(next);
              const pick = r.passages.find(
                (p) => next === "all" || p.band === next,
              );
              if (pick) focus(pick);
            }}
          >
            <option value="all">All passages</option>
            {(["human", "review", "ai"] as const).map((b) => (
              <option
                key={b}
                value={b}
                disabled={!r.passages.some((p) => p.band === b)}
              >
                {bands[b]}
              </option>
            ))}
          </select>
        </div>
        <p>
          Select a sentence to see its context. Underlines mark sentences tested
          by removal.
        </p>
        <div className={t.reader}>
          {passages.map((p) => {
            const chars = Array.from(p.text);
            return (
              <section
                key={p.id}
                data-band={p.band}
                data-selected={p.id === id}
              >
                <button className={t.passageTitle} onClick={() => focus(p)}>
                  <span>Passage {p.id}</span>
                  <span>
                    {bands[p.band]} · {pct(p.score)}
                  </span>
                </button>
                <div className={t.prose}>
                  {p.sentences.map((v, j) => (
                    <button
                      key={j}
                      onClick={() => focus(p, j)}
                      data-tested={v.change !== null}
                      aria-pressed={p.id === id && j === sentence}
                    >
                      {chars.slice(v.start, v.end).join("")}
                    </button>
                  ))}
                </div>
                {p.id === id && active && (
                  <div className={t.inline}>
                    <strong>
                      Sentence {(sentence ?? 0) + 1} · {active.words} words
                    </strong>
                    <p>
                      {active.change === null
                        ? "No removal test for this sentence. The colour reflects its passage."
                        : `Including this sentence changed the passage AI score by ${delta(active.change)}. The score without it was ${pct(p.score - active.change)}.`}
                    </p>
                  </div>
                )}
              </section>
            );
          })}
        </div>
      </section>
      <aside className={`${s.panel} ${t.sticky}`}>
        <h2>Passage {selected.id}</h2>
        <p>
          {selected.words} words · {selected.sentences.length} sentence units
        </p>
        <div className={t.readout} data-band={selected.band}>
          <strong>{pct(selected.score)}</strong>
          <small>AI score · {bands[selected.band]}</small>
        </div>
        {selected.change !== null && (
          <p>
            Including this passage changed the document score by{" "}
            <strong>{delta(selected.change)}</strong>.
          </p>
        )}
        {selected.similarity !== undefined && (
          <p>
            Similarity to the previous passage ·{" "}
            {selected.similarity.toFixed(3)}
          </p>
        )}
        <div className={t.values}>
          {r.models.map((m) => (
            <div key={m.key}>
              <span>{m.title}</span>
              <strong>{pct(selected.signals[m.key])}</strong>
            </div>
          ))}
        </div>
        <details open>
          <summary>How to read changes</summary>
          <p>{r.method.removal}</p>
          <p>
            One pp is one percentage point. A sentence can change the score
            without identifying its author.
          </p>
        </details>
      </aside>
    </div>
  );
}

function Models({ report: r }: { report: Report }) {
  return (
    <section className={s.panel}>
      <h2>Model comparison</h2>
      <p>{r.method.formula}</p>
      <div className={t.modelGrid}>
        {r.models.map((m) => (
          <section key={m.key}>
            <div className={s.row}>
              <h3>{m.title}</h3>
              <b>{pct(m.score)}</b>
            </div>
            <div className={s.meter}>
              <span style={{ width: pct(m.score) }} />
            </div>
            <p>{m.detail}</p>
            <small>
              {m.weight == null
                ? "Comparison only"
                : `Weight ${m.weight.toFixed(4)} · Effect ${delta(m.effect ?? 0)}`}
            </small>
          </section>
        ))}
      </div>
      <h3 className={s.subheading}>Decision calculation</h3>
      <p>
        These bars show each model’s word-weighted AI score. A logit is the
        logarithm of AI odds. The intercept is {r.method.intercept.toFixed(4)}.
        The sigmoid maps the weighted sum z to 1 / (1 + exp(−z)). The
        calculation uses unrounded passage values.
      </p>
      <p>
        The effect is the change in percentage points (pp) compared with setting
        that input to a neutral 50%. The other inputs remain fixed.
      </p>
      <p className={s.note}>
        We selected the lowest validation Brier score. This measures squared
        prediction error on separate development examples. The threshold set and
        final test sets were kept separate.
      </p>
      <details>
        <summary>Compare validation results</summary>
        <div className={t.values}>
          {Object.entries(r.evaluation.candidates).map(([k, v]) => (
            <div key={k}>
              <span>
                {k} {r.evaluation.selected === k ? "· Selected" : ""}
              </span>
              <strong>{v.validation.brier.toFixed(4)}</strong>
            </div>
          ))}
        </div>
      </details>
    </section>
  );
}
function Metrics({ report: r }: { report: Report }) {
  return (
    <section className={s.panel}>
      <h2>Writing style and predictability</h2>
      {r.measurements.map((group) => (
        <div key={group.title} className={s.readings}>
          <h3>{group.title}</h3>
          <p className={t.groupNote}>{group.note}</p>
          {group.readings.map((v) => (
            <div key={v.title}>
              <strong>{v.title}</strong>
              <b>
                {v.value === null
                  ? "Unavailable"
                  : `${Number(v.value.toPrecision(4))} ${v.unit}`}
              </b>
              <p>{v.detail}</p>
            </div>
          ))}
        </div>
      ))}
    </section>
  );
}

function Evaluation({ report: r }: { report: Report }) {
  const [mode, setMode] = useState("Outcomes");
  const e = r.evaluation,
    mix = e.mixed;
  const columns =
    mode === "Outcomes"
      ? ["Texts", "Binary", "Interval", "Review", "False flags", "Misses"]
      : mode === "Detection"
        ? ["Precision", "Recall", "Specificity", "F1", "AUC", "AP"]
        : ["Balanced", "Coverage", "AI recall", "Flag rate", "Brier", "ECE"];
  function values(v: EvaluationRow) {
    if (mode === "Outcomes")
      return [
        v.n,
        pct(v.accuracy),
        v.ci.map((n) => Math.round(n * 100) + "%").join(" – "),
        v.review,
        v.false_flags,
        v.misses,
      ];
    if (mode === "Detection")
      return [
        v.precision,
        v.recall,
        v.specificity,
        v.f1,
        v.auc,
        v.average_precision,
      ].map(pct);
    return [
      pct(v.balanced_accuracy),
      pct(v.coverage),
      pct(v.ai_recall),
      pct(v.flag_rate),
      v.brier.toFixed(3),
      v.ece.toFixed(3),
    ];
  }
  return (
    <section className={s.panel}>
      <h2>Measured performance</h2>
      <p>
        DetectRL-X compares paired human and generated writing. Qwen-Max was
        excluded from local fitting. MAGE tests domains held out from
        development. Its rewrite checks reuse human controls. Rows overlap and
        should not be added together. Counts use the score thresholds before
        upload screening.
      </p>
      {e.pilot && (
        <p className={s.note}>
          The first model scored {pct(e.pilot["DetectRL-X"])} on DetectRL-X and{" "}
          {pct(e.pilot.MAGE)} on MAGE at a 50% cutoff. We broadened calibration
          on separate development texts and tested again. TextSight was kept for
          a fresh check.
        </p>
      )}
      {e.heldout.TextSight && (
        <p className={s.alert}>
          TextSight includes {e.heldout.TextSight.human} human and{" "}
          {e.heldout.TextSight.ai} AI excerpts. Its balanced accuracy was{" "}
          {pct(e.heldout.TextSight.balanced_accuracy)}. At the review
          thresholds, the detector flagged {e.heldout.TextSight.false_flags} of{" "}
          {e.heldout.TextSight.human} human samples and detected{" "}
          {pct(e.heldout.TextSight.ai_recall)} of the AI samples.
        </p>
      )}
      <div className={s.toggle}>
        {["Outcomes", "Detection", "Reliability"].map((v) => (
          <button key={v} aria-pressed={mode === v} onClick={() => setMode(v)}>
            {v}
          </button>
        ))}
      </div>
      <p>
        {mode === "Outcomes"
          ? "Binary accuracy uses a 50% cutoff before review. The interval is an approximate 95% range. False flags and misses count only automatic decisions."
          : mode === "Detection"
            ? "Detection metrics use a 50% cutoff on the full sample. AUC and average precision (AP) compare rankings."
            : "Balanced accuracy weights both classes equally at 50%. AI recall and human false flag rate use the review thresholds. Brier and ECE measure score error on all examples."}
      </p>
      <div className={s.tablewrap}>
        <table>
          <thead>
            <tr>
              <th>Cohort</th>
              {columns.map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {Object.entries(e.heldout).map(([k, v]) => (
              <tr key={k}>
                <th scope="row">{k}</th>
                {values(v).map((value, i) => (
                  <td key={columns[i]} data-label={columns[i]}>
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {e.challenge_sources && (
        <details>
          <summary>TextSight results by source</summary>
          {Object.entries(e.challenge_sources).map(([name, v]) => (
            <p key={name}>
              <strong>{name}</strong> · {v.n} {v.label ? "AI" : "human"} samples
              · {v.calls_human} called human ·{" "}
              {v.n - v.calls_human - v.calls_ai} for review · {v.calls_ai}{" "}
              called AI
            </p>
          ))}
        </details>
      )}
      <h3 className={s.subheading}>Mixed writing experiment</h3>
      <p>
        Opposite signals appeared in {mix.conflicting} of {mix.pairs} simulated
        human and AI pairs. The same check flagged {mix.human_controls} of{" "}
        {mix.controls_per_class} human-only and {mix.ai_controls} of{" "}
        {mix.controls_per_class} AI-only pairs. This experiment uses known
        boundaries. Real edits can be much harder to detect.
      </p>
      <p className={s.alert}>
        The sources can overlap third-party pretraining. A rewritten human
        passage tests AI editing and cannot establish that the original author
        used AI.
      </p>
      <details>
        <summary>Compare individual models at a 50% cutoff</summary>
        {Object.entries(e.individual).map(([name, models]) => (
          <div key={name}>
            <h3 className={s.subheading}>{name}</h3>
            <div className={t.values}>
              {Object.entries(models).map(([k, v]) => (
                <div key={k}>
                  <span>{r.models.find((m) => m.key === k)?.title}</span>
                  <strong>{pct(v.accuracy)}</strong>
                </div>
              ))}
            </div>
          </div>
        ))}
      </details>
      <details>
        <summary>Metric glossary</summary>
        {r.glossary.map(([k, v]) => (
          <p key={k}>
            <strong>{k}</strong> · {v}
          </p>
        ))}
      </details>
    </section>
  );
}

function Source({ report: r }: { report: Report }) {
  const m = r.metadata;
  const values = [
    ["Document", m.filename],
    ["Format", m.format],
    ["Language", m.language],
    ["Submitted", new Date(m.created_at).toLocaleString()],
    ["Original size", `${m.size_bytes.toLocaleString()} bytes`],
    ["Source SHA-256", m.sha256],
    ["Extraction", m.extraction],
    ["Characters", m.characters],
    ["Paragraphs", m.paragraphs],
    ["Sentence units", m.sentences],
    ["Reading time", `${m.minutes} min at 220 words per minute`],
    ["Processed words", `${m.covered_words} / ${m.words}`],
    ["Passages", m.passages],
    [
      "Encoder tokens",
      Object.entries(m.tokens)
        .map(([k, v]) => `${k} · ${v}`)
        .join(" / "),
    ],
    ["Policy", `${r.method.name} · v${r.version}`],
    ["Analysis time", `${m.analysis_ms} ms`],
    ["Evaluation manifest", r.evaluation.manifest_sha256],
  ];
  return (
    <section className={s.panel}>
      <h2>Source and processing</h2>
      <p>
        The file digest identifies the submitted bytes. Coverage refers to the
        extracted text. Paragraphs use blank lines and word counts use spaces.
        Every tokenizer window is included.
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

export default function TextReport({
  report: r,
  result,
  onReset,
}: {
  report: Report;
  result: DetectionResponse;
  onReset?: () => void;
}) {
  const [current, setCurrent] = useState<Section>("Overview");
  const [redact, setRedact] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const article = useRef<HTMLElement>(null);
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    article.current?.scrollIntoView({ block: "start", behavior: "instant" });
  }, [result.detection_id]);
  const d = r.decision,
    m = r.metadata;
  const Icon = d.manual_review
    ? CircleHelp
    : d.state === "human"
      ? ShieldCheck
      : ScanText;
  async function download(format: "pdf" | "json") {
    setBusy(format);
    setError("");
    try {
      const { data } = await api.get<Blob>(
        `/detect/text/${result.detection_id}/report.${format}`,
        { params: { redact }, responseType: "blob" },
      );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(data);
      a.download = `text-analysis-${result.detection_id}${redact ? "-redacted" : ""}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    } catch (e) {
      setError(getApiErrorMessage(e));
    } finally {
      setBusy("");
    }
  }
  return (
    <article
      className={s.workspace}
      ref={article}
      aria-label="Text analysis report"
    >
      <header className={s.heading}>
        <div>
          <Link className={s.eyebrow} href="/history">
            <ArrowLeft size={14} /> History / Report #{result.detection_id}
          </Link>
          <h1>Text report</h1>
        </div>
        <div className={s.actions}>
          {onReset ? (
            <button className={s.secondary} onClick={onReset}>
              <Plus size={16} />
              New analysis
            </button>
          ) : (
            <Link className={s.secondary} href="/upload/text">
              <Plus size={16} />
              New analysis
            </Link>
          )}
          <button
            className={s.secondary}
            disabled={!!busy}
            onClick={() => download("json")}
          >
            {busy === "json" ? (
              <LoaderCircle className={s.spin} size={17} />
            ) : (
              <FileJson size={16} />
            )}
            JSON
          </button>
          <button
            className={s.primary}
            disabled={!!busy}
            onClick={() => download("pdf")}
          >
            {busy === "pdf" ? (
              <LoaderCircle className={s.spin} size={17} />
            ) : (
              <Download size={17} />
            )}
            Download PDF
          </button>
        </div>
      </header>
      <label className={t.redact}>
        <input
          type="checkbox"
          checked={redact}
          onChange={(ev) => setRedact(ev.target.checked)}
          disabled={!!busy}
        />
        <LockKeyhole size={14} />
        Omit text, filename and source hash from downloads
      </label>
      {error && (
        <p className={s.error} role="alert">
          {error}
        </p>
      )}
      <section className={t.assessment} data-band={d.state}>
        <div>
          <span className={s.status}>
            <Icon size={16} />
            {d.manual_review ? "Review needed" : "Model assessment"}
          </span>
          <h2 aria-live="polite">{d.label}</h2>
          <p>{d.reason}</p>
          <div className={s.balance}>
            <div className={s.row}>
              <strong>
                Human <span>{pct(d.human_score)}</span>
              </strong>
              <strong>
                AI <span>{pct(d.ai_score)}</span>
              </strong>
            </div>
            <div className={s.track}>
              <i style={{ width: pct(d.human_score) }} />
              <i style={{ width: pct(d.ai_score) }} />
            </div>
            <p>
              Class scores describe model preference. They do not measure the
              percentage of words written by AI.
            </p>
          </div>
        </div>
        <aside>
          <div className={t.identity}>
            <FileJson size={21} />
            <strong>{m.filename}</strong>
          </div>
          <dl className={s.stats}>
            {[
              ["Words", m.words.toLocaleString()],
              ["Passages", m.passages],
              ["Coverage", pct(m.covered_words / m.words)],
              ["Reading time", `${m.minutes} min`],
            ].map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          <small>
            {m.format} · {m.language} · {(m.analysis_ms / 1000).toFixed(2)} s
          </small>
        </aside>
      </section>
      <div className={s.content}>
        <nav ref={nav} className={s.sections} aria-label="Text report sections">
          {sections.map(([name, Icon]) => (
            <button
              key={name}
              aria-pressed={current === name}
              onClick={() => setCurrent(name)}
            >
              <Icon size={16} />
              {name}
            </button>
          ))}
        </nav>
        {current === "Overview" && (
          <Overview
            report={r}
            go={() => {
              setCurrent("Passages");
              nav.current?.scrollIntoView({ block: "start" });
            }}
          />
        )}
        {current === "Passages" && <Reader report={r} />}
        {current === "Writing style" && <Metrics report={r} />}
        {current === "Models" && <Models report={r} />}
        {current === "Evaluation" && <Evaluation report={r} />}
        {current === "Source" && <Source report={r} />}
      </div>
    </article>
  );
}
