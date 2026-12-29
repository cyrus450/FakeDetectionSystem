"use client";
import { useState, useRef } from "react";
import {
  ImageIcon,
  FileText,
  ScanFace,
  ScanText,
  ArrowUpRight,
  X,
  BrainCircuit,
} from "lucide-react";
import type { ModelInfo } from "@/types/model";
import Scene from "./scene";

// These captions describe the artwork. Runtime metadata and availability always come from the registry.
const diagrams: Record<
  string,
  { index: number; name: string; task: string; description: string; labels: string[] }
> = {
  primary_image_detector: {
    index: 0,
    name: "Deepfake detector",
    task: "Image classification",
    description: "Classifies an image using a pretrained vision model.",
    labels: ["Image", "Vision features", "Classifier"],
  },
  image_generation: {
    index: 1,
    name: "SigLIP / Generation",
    task: "AI generation",
    description: "Checks an image for signs of AI generation.",
    labels: ["Image", "Layer 12", "Classifier"],
  },
  image_portrait: {
    index: 2,
    name: "SigLIP / Portrait",
    task: "Portrait manipulation",
    description: "Looks for signs of facial editing in a portrait.",
    labels: ["Portrait", "Layer 3", "Linear classifier"],
  },
  text_reference: {
    index: 3,
    name: "RoBERTa",
    task: "Reference classifier",
    description: "Compares English writing with model-generated answers.",
    labels: ["Words", "RoBERTa", "Classifier"],
  },
  text_e5: {
    index: 4,
    name: "E5 Small",
    task: "Writing analysis",
    description: "Checks writing patterns in English prose.",
    labels: ["Words", "E5 encoder", "Classifier"],
  },
  text_desklib: {
    index: 5,
    name: "Desklib DeBERTa",
    task: "Writing analysis",
    description: "Examines passages in their surrounding context.",
    labels: ["Words", "DeBERTa", "Classifier"],
  },
  text_style: {
    index: 6,
    name: "Writing style",
    task: "Style measurements",
    description: "Compares 13 measurements of writing style.",
    labels: ["Passage", "13 features", "Classifier"],
  },
  text_patterns: {
    index: 7,
    name: "Character patterns",
    task: "Character patterns",
    description: "Examines repeating groups of three to five characters.",
    labels: ["Text", "Character groups", "Classifier"],
  },
  text_embedding: {
    index: 8,
    name: "E5 passage features",
    task: "Passage features",
    description: "Compares features from the ninth layer of E5.",
    labels: ["Passage", "E5 layer 9", "Classifier"],
  },
  text_detector: {
    index: 9,
    name: "English text analysis",
    task: "Ensemble decision",
    description: "Combines evidence from passages across a document.",
    labels: ["Passages", "Model scores", "Ensemble"],
  },
};
function diagram(m: ModelInfo) {
  return Object.hasOwn(diagrams, m.id)
    ? diagrams[m.id]
    : {
        index: -1,
        name: m.name,
        task: m.task,
        description: m.description,
        labels: ["Input", "Features", "Output"],
      };
}
function Status({ loaded }: { loaded: boolean }) {
  return (
    <span className={loaded ? "state" : "state off"}>{loaded ? "Loaded" : "Unavailable"}</span>
  );
}

export default function ModelExplorer({ models }: { models: ModelInfo[] }) {
  const [filter, setFilter] = useState("all");
  const [selected, setSelected] = useState("image_portrait");
  const details = useRef<HTMLDialogElement>(null);
  const hero = useRef<HTMLElement>(null);
  const kinds = ["all", ...new Set(models.map((m) => m.media_type))];
  const filtered = models.filter((m) => filter === "all" || filter === m.media_type);
  const current = filtered.find((m) => m.id === selected) ?? filtered[0] ?? models[0];
  const spec = diagram(current);
  const [name, variant] = spec.name.split(" / ");
  const Icon =
    current.media_type === "image"
      ? ScanFace
      : current.media_type === "text"
        ? ScanText
        : BrainCircuit;
  function choose(id: string) {
    setSelected(id);
    if ((hero.current?.getBoundingClientRect().top ?? 0) < 0)
      window.scrollTo({
        top: 0,
        behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      });
  }
  return (
    <div className="view" data-page="models">
      <section ref={hero} className="visual modelHero" data-kind={current.media_type}>
        <div className="spec" aria-live="polite">
          <div className="eyebrow">
            <Icon size={16} />
            {current.media_type} model <Status loaded={current.loaded} />
          </div>
          <h2>
            {name}
            {variant && (
              <>
                {" "}
                <span>/</span> <em>{variant}</em>
              </>
            )}
          </h2>
          <p>{spec.description}</p>
          <dl>
            <dt>Architecture</dt>
            <dd>{current.architecture}</dd>
            <dt>Device</dt>
            <dd>{current.device}</dd>
            <dt>Version</dt>
            <dd>{current.version}</dd>
          </dl>
          <button className="link" onClick={() => details.current?.showModal()}>
            Model details <ArrowUpRight size={15} />
          </button>
        </div>
        <div
          className="pipeline"
          role="img"
          aria-label={"Illustrated model flow. " + spec.labels.join(" to ")}
          title="Illustrated model flow. The status badge shows availability."
        >
          <Scene kind="pipeline" index={spec.index} />
          <div className="legend">
            {spec.labels.map((label) => (
              <span key={label}>{label}</span>
            ))}
          </div>
        </div>
      </section>
      <div className="sec registry">
        <div>
          <h3>Model registry</h3>
          <span className="totals">
            {models.filter((m) => m.loaded).length} of {models.length} loaded
          </span>
        </div>
        <div className="segments" role="group" aria-label="Filter models">
          {kinds.map((kind) => (
            <button
              key={kind}
              aria-pressed={filter === kind}
              onClick={() => {
                setFilter(kind);
                if (kind !== "all" && current.media_type !== kind)
                  setSelected(models.find((m) => m.media_type === kind)!.id);
              }}
            >
              {kind === "image" ? (
                <ImageIcon size={15} />
              ) : kind === "text" ? (
                <FileText size={15} />
              ) : null}
              {kind[0]?.toUpperCase() + kind.slice(1)}{" "}
              <span>{models.filter((m) => kind === "all" || m.media_type === kind).length}</span>
            </button>
          ))}
        </div>
      </div>
      <div className="modelsGrid">
        {filtered.map((m) => {
          const art = diagram(m);
          const Media =
            m.media_type === "image"
              ? ImageIcon
              : m.media_type === "text"
                ? FileText
                : BrainCircuit;
          return (
            <button
              key={m.id}
              className="modelCard"
              data-kind={m.media_type}
              onClick={() => choose(m.id)}
              title={m.name}
              aria-pressed={current.id === m.id}
            >
              <Scene kind="model" index={art.index} />
              <span className="toplabel">
                <Media size={15} />
                {m.media_type} <Status loaded={m.loaded} />
              </span>
              <strong>{art.name}</strong>
              <small>
                {art.task} <b>·</b> {m.device}
              </small>
            </button>
          );
        })}
      </div>
      <dialog
        ref={details}
        aria-labelledby="model-title"
        onClick={(e) => {
          if (e.target === e.currentTarget) details.current?.close();
        }}
      >
        <button
          className="exit"
          aria-label="Close details"
          onClick={() => details.current?.close()}
        >
          <X size={18} />
        </button>
        <div className="modalContent">
          <Status loaded={current.loaded} />
          <h3 id="model-title">{current.name}</h3>
          <p>{current.description}</p>
          <dl>
            {(
              [
                "id",
                "media_type",
                "task",
                "architecture",
                "framework",
                "device",
                "version",
                "author",
              ] as const
            ).map((key) => (
              <div key={key}>
                <dt>
                  {key === "id"
                    ? "ID"
                    : key === "media_type"
                      ? "Modality"
                      : key.charAt(0).toUpperCase() + key.slice(1)}
                </dt>
                <dd>{current[key] || "—"}</dd>
              </div>
            ))}
          </dl>
          <p>
            The diagram illustrates the model’s role. Availability comes from the last registry
            refresh.
          </p>
        </div>
      </dialog>
    </div>
  );
}
