"use client";

import { ModelInfo } from "@/types/model";

interface Props {

  title: string;

  model: ModelInfo;

}

export default function ModelCard({
  title,
  model,
}: Props) {

  return (

    <div className="rounded-3xl border border-zinc-800 bg-[#0b1220] p-6 transition hover:border-violet-500">

      <div className="mb-6 flex items-center justify-between">

        <h2 className="text-xl font-bold text-white">

          {title}

        </h2>

        <span
          className={`rounded-full px-3 py-1 text-sm font-semibold ${
            model.loaded
              ? "bg-green-500/20 text-green-400"
              : "bg-red-500/20 text-red-400"
          }`}
        >

          {model.loaded
            ? "Loaded"
            : "Offline"}

        </span>

      </div>

      <div className="space-y-3 text-sm">

        <Row
          label="Model"
          value={model.name}
        />

        <Row
          label="Version"
          value={model.version}
        />

        <Row
          label="Media Type"
          value={model.media_type}
        />

        <Row
          label="Task"
          value={model.task}
        />

        <Row
          label="Architecture"
          value={model.architecture}
        />

        <Row
          label="Framework"
          value={model.framework}
        />

        <Row
          label="Device"
          value={model.device}
        />

        <Row
          label="Author"
          value={model.author}
        />

        <Row
          label="Description"
          value={model.description}
        />

      </div>

    </div>

  );

}

function Row({
  label,
  value,
}: {
  label: string;
  value?: string | number;
}) {

  return (

    <div className="flex justify-between gap-4 border-b border-zinc-800 pb-2">

      <span className="text-zinc-400">

        {label}

      </span>

      <span className="text-right text-white break-all">

        {value ?? "-"}

      </span>

    </div>

  );

}