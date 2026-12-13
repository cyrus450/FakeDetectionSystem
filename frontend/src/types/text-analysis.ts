export type TextBand = "human" | "review" | "ai";
export type TextPassage = {
  id: number;
  text: string;
  words: number;
  score: number;
  band: TextBand;
  change: number | null;
  similarity?: number;
  signals: Record<string, number>;
  sentences: {
    start: number;
    end: number;
    words: number;
    change: number | null;
  }[];
};
export type EvaluationRow = {
  n: number;
  accuracy: number;
  balanced_accuracy: number;
  human: number;
  ai: number;
  ci: number[];
  review: number;
  coverage: number;
  false_flags: number;
  flag_rate: number;
  misses: number;
  correct: number;
  specificity: number;
  precision: number;
  recall: number;
  f1: number;
  auc: number;
  average_precision: number;
  brier: number;
  ece: number;
  ai_recall: number;
  confusion: number[][];
};
export interface TextAnalysisReport {
  kind: "text";
  version: string;
  prediction: string;
  confidence: number;
  decision: {
    state: TextBand | "mixed" | "short" | "limited";
    label: string;
    reason: string;
    effect: string;
    ai_score: number;
    human_score: number;
    low: number;
    high: number;
    manual_review: boolean;
    benchmark_note?: string;
  };
  metadata: {
    filename: string;
    format: string;
    size_bytes: number;
    created_at: string;
    sha256: string;
    language: string;
    passages: number;
    words: number;
    covered_words: number;
    sentences: number;
    paragraphs: number;
    characters: number;
    minutes: number;
    analysis_ms: number;
    extraction: string;
    tokens: Record<string, number>;
  };
  models: {
    key: string;
    title: string;
    detail: string;
    score: number;
    weight: number | null;
    effect: number | null;
  }[];
  method: {
    name: string;
    intercept: number;
    formula: string;
    rule: string;
    removal: string;
  };
  passages: TextPassage[];
  measurements: {
    title: string;
    note: string;
    readings: {
      title: string;
      value: number | null;
      unit: string;
      detail: string;
    }[];
  }[];
  evaluation: {
    heldout: Record<string, EvaluationRow>;
    individual: Record<string, Record<string, EvaluationRow>>;
    pilot?: { "DetectRL-X": number; MAGE: number };
    challenge_sources?: Record<
      string,
      { n: number; label: number; calls_human: number; calls_ai: number }
    >;
    mixed: {
      pairs: number;
      conflicting: number;
      human_controls: number;
      ai_controls: number;
      controls_per_class: number;
    };
    counts: Record<string, number>;
    selected: string;
    candidates: Record<string, { validation: EvaluationRow }>;
    manifest_sha256: string;
  };
  glossary: [string, string][];
  limitations: string[];
  checks: string[];
}
