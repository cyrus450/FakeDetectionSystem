"use client";

import { useState } from "react";
import {
  Camera,
  WandSparkles,
  ScanFace,
  ScanSearch,
  Activity,
} from "lucide-react";
import type { ImageAnalysisReport as Report } from "@/services/upload.service";
import s from "./image.module.css";
import v from "./v3.module.css";

type Props = { report: Report };
const pct = (n: number) => `${(n * 100).toFixed(1)}%`;

export function Findings({ report: r }: Props) {
  const a = r.assessment,
    m = r.visual_analysis;
  if (!a || !m) return null;
  const face = m.portrait_score;
  const facts = [
    {
      title: "Origin",
      Icon: Camera,
      status: a.origin,
      note:
        a.scope === "signed"
          ? a.tool || "Trusted declaration"
          : a.camera
            ? a.camera + " · unsigned"
            : "Camera unverified",
    },
    {
      title: "Editing",
      Icon: WandSparkles,
      status: a.edits,
      note: a.edit_tool
        ? a.edit_tool + " · unsigned"
        : a.scope === "signed"
          ? "Check the signed actions"
          : "History may be incomplete",
    },
    {
      title: "Portrait",
      Icon: ScanFace,
      status: a.face,
      note:
        face == null
          ? "Requires a dominant face"
          : pct(face) + " facial edit score",
    },
  ];
  return (
    <div className={v.findings} aria-label="Independent findings">
      {facts.map(({ title, Icon, status, note }) => (
        <div key={title}>
          <span>
            <Icon size={16} />
            {title}
          </span>
          <strong>{status}</strong>
          <small>{note}</small>
        </div>
      ))}
    </div>
  );
}

export function RegionScan({ report: r }: Props) {
  const m = r.visual_analysis,
    scan = m?.scan;
  const [index, setIndex] = useState(4);
  const region = scan?.[index] || scan?.[0];
  if (!m || !region || !scan)
    return (
      <section className={s.panel}>
        <h2>Regional scan unavailable</h2>
        <p>
          This check needs at least 384 pixels on both sides and a working
          region model.
        </p>
      </section>
    );
  const [w, h] = m.size;
  const [x, y, right, bottom] = region.box;
  return (
    <section className={s.panel}>
      <div className={v.kicker}>
        <ScanSearch size={16} /> Regional scan · Guard
      </div>
      <h2>Explore the image</h2>
      <p>
        Choose a window to see its location and artificial-image score. Windows
        overlap. A high value can come from texture or compression. It cannot
        pinpoint an edit.
      </p>
      <div className={v.scan}>
        <div className={v.canvas}>
          <svg
            role="img"
            aria-label={`Region ${region.type} on the original image`}
            viewBox={`0 0 ${w} ${h}`}
          >
            <image
              href={r.visuals.files.original}
              width={w}
              height={h}
              preserveAspectRatio="none"
            />
            <path
              fill="#03091799"
              fillRule="evenodd"
              d={`M0,0H${w}V${h}H0Z M${x},${y}H${right}V${bottom}H${x}Z`}
            />
            <rect
              x={x}
              y={y}
              width={right - x}
              height={bottom - y}
              stroke="#76ffed"
              fill="none"
              strokeWidth={3}
              vectorEffect="non-scaling-stroke"
            />
          </svg>
        </div>
        <div className={v.selector}>
          <div className={v.buttons}>
            {scan.map((b, i) => (
              <button
                key={b.type}
                aria-pressed={b === region}
                aria-label={`Window ${b.type} · ${pct(b.score)}`}
                style={{
                  backgroundColor: `rgba(119,100,239,${0.07 + b.score * 0.45})`,
                }}
                onClick={() => setIndex(i)}
              >
                <span>{b.type}</span>
                <b>{pct(b.score)}</b>
              </button>
            ))}
          </div>
          <div className={v.selection} aria-live="polite">
            <strong>
              {region.type} · {right - x} × {bottom - y} px
            </strong>
            <small>
              From ({x}, {y}) to ({right}, {bottom})
            </small>
          </div>
          <p>
            Darker purple indicates a weaker signal. These context windows are
            diagnostic only. The native crop average appears under Decision.
          </p>
        </div>
      </div>
    </section>
  );
}

export function Capture({ report: r }: Props) {
  const a = r.assessment;
  if (!a) return null;
  return (
    <section className={s.panel}>
      <div className={v.kicker}>
        <Activity size={16} /> Capture &amp; processing
      </div>
      <h2>{a.camera || "Camera unknown"}</h2>
      <p>{a.limitations}</p>
      {a.edit_tool && (
        <p className={v.notice}>
          The file mentions <strong>{a.edit_tool}</strong>. Its presence alone
          cannot establish which pixels changed.
        </p>
      )}
      {a.signals.Processing && (
        <p>
          {a.signals.Processing} Multi-frame photography and HDR can change
          texture and grain.
        </p>
      )}
      <div className={v.sampling}>
        {r.visual_analysis?.sampling?.map((q) => (
          <div key={q.title}>
            <span>{q.title}</span>
            <b>{q.value}</b>
            <small>{q.detail}</small>
          </div>
        ))}
      </div>
      <p>
        Measured on a central square up to 512 pixels wide. These readings
        provide context only. No individual camera is identified.
      </p>
    </section>
  );
}

export function CameraTests({ report: r }: Props) {
  const {
    phone_tests: groups,
    benchmarks,
    validation,
    device_tests,
  } = r.evidence;
  if (!groups) return null;
  const names: Record<string, string> = {
    phone_test: "SCIMD · 224 px",
    flower: "Flower photos · A",
    camera_test: "LICAM · low light",
  };
  return (
    <section className={s.panel}>
      <h2>Photo-only checks</h2>
      <p>
        Each row contains photographs only. These checks measure false alarms
        and review rates. They cannot measure how many generated images the
        model would catch.
      </p>
      <div className={v.tests}>
        {Object.entries(groups).map(([key, { v2, v3 }]) => (
          <div key={key}>
            <strong>{names[key] || key}</strong>
            <small>{v3.n} images</small>
            {[v2, v3].map(({ n, counts }, i) => {
              const a = counts.photo_accepted || 0,
                b = counts.photo_review || 0,
                c = counts.photo_flagged || 0;
              return (
                <div key={i} className={v.meter}>
                  <small>
                    V{i + 2} · {a} accepted · {b} review · {c} flagged
                  </small>
                  <div>
                    <i style={{ width: `${(100 * a) / n}%` }} />
                    <i style={{ width: `${(100 * b) / n}%` }} />
                    <i style={{ width: `${(100 * c) / n}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        ))}
      </div>
      <p>
        SCIMD holds out four phone models. Flower photos cover one subject.
        LICAM uses related crops of low-light scenes. None establishes a general
        iPhone accuracy rate.
      </p>
      <details className={v.audit}>
        <summary>Phone models and error counts</summary>
        {Object.entries(device_tests || {}).map(([name, { n, counts: c }]) => (
          <p key={name}>
            {name} · {n} tested · {c.photo_accepted || 0} accepted ·{" "}
            {c.photo_review || 0} review · {c.photo_flagged || 0} flagged
          </p>
        ))}
      </details>
      <details className={v.audit}>
        <summary>Calibration and model selection</summary>
        <p>
          Lower is better for both measures. Brier is mean squared error against
          the labels. Expected calibration error (ECE) compares scores with
          observed frequencies across ten score bands. Both depend on the sample
          mix.
        </p>
        {benchmarks.map((b) => (
          <p key={b.name + b.variant}>
            {b.name} · {b.variant} · Brier {b.brier?.toFixed(3)} · ECE{" "}
            {b.ece?.toFixed(3)}
          </p>
        ))}
        <h3>Generation validation</h3>
        <p>Selected blend · {r.evidence.selected}</p>
        {r.evidence.residual_comparison?.map((x) => (
          <p key={x.model}>
            {x.model} · best group average {x.macro_brier.toFixed(3)}
          </p>
        ))}
        <p>
          Only blends with nonnegative weights and additive explanations were
          eligible. Selection minimized the average Brier error across
          validation groups defined by source and class. Comparisons used
          separate images from the final checks.
        </p>
        {validation?.map((x) => (
          <p key={x.name}>
            {x.name} · Group average {x.macro_brier.toFixed(3)} · Brier{" "}
            {x.brier.toFixed(3)} · ECE {x.ece.toFixed(3)} ·{" "}
            {x.automatic_eligible ? "eligible" : "comparison"}
          </p>
        ))}
      </details>
    </section>
  );
}
