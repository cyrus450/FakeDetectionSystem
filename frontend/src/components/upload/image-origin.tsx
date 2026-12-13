"use client";
import { useState, useEffect } from "react";
import {
  BadgeCheck,
  MessageSquareText,
  Scan,
  Route,
  Waves,
  FileSearch,
  ChevronDown,
  Check,
} from "lucide-react";
import Link from "next/link";
import api, { getApiErrorMessage } from "@/lib/api";
import type { ImageAnalysisReport as Report } from "@/services/upload.service";
import s from "./image.module.css";
import ui from "./origin.module.css";

const pct = (x: number) => (x * 100).toFixed(2) + "%";
export function Origin({ report: r }: { report: Report }) {
  const { origin: o, visual_analysis: v, decision: d } = r;
  const [active, setActive] = useState(0);
  if (!o) return null;
  const region = v?.regions[active];
  const src = v?.source;
  return (
    <div className={ui.stack}>
      <div className={s.split}>
        <section className={s.panel}>
          <div className={s.row}>
            <h2>Content Credentials</h2>
            <span className={ui.badge} data-valid={o.status === "trusted"}>
              {o.status === "trusted" ? (
                <BadgeCheck size={16} />
              ) : (
                <FileSearch size={16} />
              )}
              {o.status}
            </span>
          </div>
          <p>{o.note}</p>
          {o.timeline.length > 0 && (
            <ol className={ui.path}>
              {o.timeline.map((step, i) => (
                <li key={i}>
                  <span>{String(i + 1).padStart(2, "0")}</span>
                  <div>
                    <small>
                      {step.action.replace("c2pa.", "")}{" "}
                      {step.algorithm && " · " + step.algorithm}
                    </small>
                    <h3>{step.description || step.type || "Signed action"}</h3>
                    <p>
                      {step.signer || step.issuer}
                      {step.agent && " · " + step.agent}
                    </p>
                    {step.time && (
                      <small>{new Date(step.time).toUTCString()}</small>
                    )}
                    {step.type && <code>{step.type}</code>}
                  </div>
                </li>
              ))}
            </ol>
          )}
          <details>
            <summary>Validation and metadata</summary>
            <dl className={ui.values}>
              {Object.entries(o.tags).map(([k, val]) => (
                <div key={k}>
                  <dt>{k} · unsigned</dt>
                  <dd>{val}</dd>
                </div>
              ))}
              {!Object.keys(o.tags).length && (
                <div>
                  <dt>Camera and software</dt>
                  <dd>No selected tags</dd>
                </div>
              )}
              {o.checks && (
                <div>
                  <dt>Successful checks</dt>
                  <dd>{o.checks.join(" · ")}</dd>
                </div>
              )}
              {!!o.notices?.length && (
                <div>
                  <dt>Validation notices</dt>
                  <dd>{o.notices.join(" · ")}</dd>
                </div>
              )}
              <div>
                <dt>Trust store SHA-256</dt>
                <dd>{o.anchor_sha256}</dd>
              </div>
            </dl>
          </details>
        </section>
        <aside className={s.panel}>
          <h2>Where it came from</h2>
          <dl className={ui.values}>
            <div>
              <dt>Verified AI issuer</dt>
              <dd>{o.issuer || "Unknown"}</dd>
            </div>
            <div>
              <dt>Declared creation tool</dt>
              <dd>{o.agent || "Unknown"}</dd>
            </div>
            <div>
              <dt>Visual family estimate</dt>
              <dd>
                {src?.estimate
                  ? src.estimate + " · unverified"
                  : src
                    ? "Withheld"
                    : "Unavailable"}
              </dd>
            </div>
          </dl>
          {src && (
            <>
              <p>
                {d.basis === "signed"
                  ? "A signed AI declaration takes priority over resemblance to another generator."
                  : src.estimate
                    ? "The family is a visual resemblance only. An exact product or version cannot be confirmed."
                    : "There is insufficient evidence to name a generator."}
              </p>
              <details>
                <summary>How attribution works</summary>
                <p>
                  The model compares {src.centers} classes across {src.families}{" "}
                  families. Top cosine similarity was{" "}
                  {src.similarity.toFixed(3)}. The lead over the next family was{" "}
                  {src.margin.toFixed(3)}. Neither value measures probability.
                </p>
                <p>
                  A family estimate requires agreement with the nearest class,
                  similarity of at least 0.65, a lead of at least 0.20 and a
                  generation score of at least 90%. Signed AI declarations and
                  review cases suppress guesses.
                </p>
                <p>{r.evidence.source_note}</p>
              </details>
            </>
          )}
          <h3 className={s.subheading}>
            <Waves size={18} />
            Watermarks
          </h3>
          <p>{o.watermarks.join(" ") || "No signed watermark declaration."}</p>
          <p>{o.watermark_note}</p>
          <h3 className={s.subheading}>
            <Route size={18} />
            Visual check · {d.visual_prediction}
          </h3>
          <p>
            Photographic {pct(d.components.real)} · Synthetic or edited{" "}
            {pct(d.components.fake)}
          </p>
          {d.visual_warnings?.map((t) => (
            <p key={t} className={s.alert}>
              {t}
            </p>
          ))}
        </aside>
      </div>
      {v && region && (
        <section className={s.panel}>
          <h2>Regional analysis</h2>
          <p>
            Select a crop to see what Guard examined. A high artificial score
            alone cannot pinpoint an edit.
          </p>
          <div className={ui.regions}>
            <div className={ui.canvas}>
              <svg
                viewBox={`0 0 ${v.size[0]} ${v.size[1]}`}
                role="img"
                aria-label={`Selected ${region.type} on the original frame`}
              >
                <image
                  href={r.visuals.files.original}
                  width={v.size[0]}
                  height={v.size[1]}
                  preserveAspectRatio="none"
                />
                <rect
                  x={region.box[0]}
                  y={region.box[1]}
                  width={region.box[2] - region.box[0]}
                  height={region.box[3] - region.box[1]}
                  fill="#64dfd22e"
                  stroke="#54ffec"
                  strokeWidth={3}
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
            </div>
            <div className={ui.tiles}>
              <small>Crop and pixel bounds · Artificial score</small>
              {v.regions.map((b, i) => (
                <button
                  key={i}
                  aria-pressed={active === i}
                  onClick={() => setActive(i)}
                >
                  <Scan size={18} />
                  <span>
                    {b.type === "Tile" ? "Tile " + (i + 1) : b.type}
                    <small>{b.box.join(", ")}</small>
                  </span>
                  <strong>{pct(b.score)}</strong>
                </button>
              ))}
              <small>
                Left, top, right and bottom on the {v.size.join(" × ")} px
                oriented file.
              </small>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}

type Feedback = {
  label: string;
  source: string;
  note: string;
  consent: boolean;
  state: string;
};
const empty: Feedback = {
  label: "",
  source: "",
  note: "",
  consent: false,
  state: "",
};
export function FeedbackForm({ id }: { id: number }) {
  const [data, set] = useState(empty);
  const [open, toggle] = useState(false);
  const [busy, wait] = useState(true);
  const [message, show] = useState("");
  const [error, fail] = useState("");
  const url = `/detect/image/${id}/feedback`;
  useEffect(() => {
    const c = new AbortController();
    api
      .get<Feedback | null>(url, { signal: c.signal })
      .then((res) => {
        if (!c.signal.aborted) set(res.data || empty);
      })
      .catch((err) => {
        if (!c.signal.aborted) fail(getApiErrorMessage(err));
      })
      .finally(() => {
        if (!c.signal.aborted) wait(false);
      });
    return () => c.abort();
  }, [url]);
  async function save(remove = false) {
    wait(true);
    fail("");
    show("");
    try {
      const res = remove
        ? await api.delete(url)
        : await api.put<Feedback>(url, {
            label: data.label,
            source: data.source,
            note: data.note,
            consent: data.consent,
          });
      set(remove ? empty : res.data);
      show(
        remove
          ? "Feedback removed."
          : "Saved for review. The original result is preserved.",
      );
      toggle(false);
    } catch (err) {
      fail(getApiErrorMessage(err));
    } finally {
      wait(false);
    }
  }
  return (
    <section className={ui.feedback}>
      <div className={ui.head}>
        <MessageSquareText size={22} />
        <div>
          <h3>
            {data.state
              ? "Feedback · " + data.state
              : "Was this result incorrect?"}
          </h3>
          <p role="status">
            {message || "Share the image’s origin or flag an uncertain result."}
          </p>
        </div>
        <button
          className={s.secondary}
          aria-expanded={open}
          onClick={() => toggle(!open)}
        >
          {open ? "Close" : data.state ? "Edit feedback" : "Give feedback"}
          <ChevronDown size={16} />
        </button>
      </div>
      {error && (
        <p role="alert" className={s.error}>
          {error}
        </p>
      )}
      {open && (
        <form
          className={ui.form}
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
        >
          <label>
            What is the correct origin?
            <select
              required
              value={data.label}
              onChange={(e) =>
                set({
                  ...data,
                  label: e.target.value,
                  consent: e.target.value === "unsure" ? false : data.consent,
                })
              }
            >
              <option value="">Choose a label</option>
              <option value="generated">AI-generated</option>
              <option value="edited">Edited · method unknown</option>
              <option value="photograph">Camera photograph</option>
              <option value="conventional">
                Photo with conventional edits
              </option>
              <option value="ai_edited">Photo with AI-assisted edits</option>
              <option value="partial">Partially generated image</option>
              <option value="facial_edit">Face swap or facial edit</option>
              <option value="unsure">Unsure · please review</option>
            </select>
          </label>
          <label>
            Tool or camera, if known
            <input
              placeholder="e.g. Gemini, Firefly, iPhone"
              maxLength={100}
              value={data.source}
              onChange={(e) => set({ ...data, source: e.target.value })}
            />
          </label>
          <label>
            How do you know?
            <textarea
              maxLength={500}
              rows={2}
              value={data.note}
              placeholder="Describe the original or how it was made. Leave out private details."
              onChange={(e) => set({ ...data, note: e.target.value })}
            />
          </label>
          <label className={ui.optin}>
            <input
              type="checkbox"
              checked={data.consent}
              disabled={data.label === "unsure"}
              onChange={(e) => set({ ...data, consent: e.target.checked })}
            />
            Allow this file’s hash, label and scores to improve my account’s
            results after review.
          </label>
          <p>
            Feedback is included in future downloads. Approval can identify an
            identical file. Only eligible photographic, generated or facial edit
            labels with consent can affect account calibration after approval
            and separate testing. Signed declarations and ambiguous edits stay
            out of calibration. Editing or withdrawing a correction revokes its
            approval.
          </p>
          <div className={s.actions}>
            <button type="submit" disabled={busy} className={s.primary}>
              <Check size={16} />
              Save feedback
            </button>
            {data.state && (
              <button
                type="button"
                disabled={busy}
                className={s.secondary}
                onClick={() => save(true)}
              >
                Remove feedback
              </button>
            )}
            <Link href="/upload/image/review" className={s.link}>
              Review older images
            </Link>
          </div>
        </form>
      )}
    </section>
  );
}
