// The "your own decision" form: its state, and the request it turns into.

export const AGENTS = ["analyst", "critic", "specialist"] as const;
export type AgentName = (typeof AGENTS)[number];
export const MIN_OPTIONS = 2;
export const MAX_OPTIONS = 6;

export interface Note {
  rating: string; // 0 to 10, or empty
  against: string; // why this agent rules the option out, or empty
}

export interface Draft {
  question: string;
  options: string[];
  notes: Record<AgentName, Note[]>; // one note per option
}

export const emptyNote = (): Note => ({ rating: "", against: "" });

export const EXAMPLE: Draft = {
  question: "Which laptop should we buy for the new design team?",
  options: ["Aero 14", "Forge 16", "Slate 15"],
  notes: {
    analyst: [{ rating: "9", against: "" }, { rating: "7.5", against: "" }, { rating: "6", against: "" }],
    critic: [{ rating: "", against: "its screen shows only 70% of the colours print work needs" }, emptyNote(), emptyNote()],
    specialist: [emptyNote(), emptyNote(), { rating: "", against: "our 3D software does not run on its graphics chip" }],
  },
};

export function addOption(d: Draft): Draft {
  const notes = { ...d.notes };
  for (const a of AGENTS) notes[a] = [...d.notes[a], emptyNote()];
  return { ...d, options: [...d.options, ""], notes };
}

export function removeOption(d: Draft, i: number): Draft {
  const notes = { ...d.notes };
  for (const a of AGENTS) notes[a] = d.notes[a].filter((_, k) => k !== i);
  return { ...d, options: d.options.filter((_, k) => k !== i), notes };
}

/** What is wrong with the form, in words, or null if it can be sent. */
export function problem(d: Draft): string | null {
  if (!d.question.trim()) return "Write the question.";
  const names = d.options.map((o) => o.trim());
  if (names.some((o) => !o)) return "Name every option, or remove the empty ones.";
  if (new Set(names.map((o) => o.toLowerCase())).size !== names.length) return "Two options have the same name.";
  for (const a of AGENTS) {
    for (const n of d.notes[a]) {
      if (n.rating.trim() === "") continue;
      const v = Number(n.rating);
      if (!Number.isFinite(v) || v < 0 || v > 10) return `The ${a}'s ratings must be from 0 to 10.`;
    }
  }
  if (!AGENTS.some((a) => d.notes[a].some((n) => n.rating.trim() || n.against.trim()))) {
    return "Give at least one agent something to go on: a rating, or a reason against an option.";
  }
  return null;
}

/** The ``custom`` part of POST /api/sessions. */
export function toRequest(d: Draft) {
  const names = d.options.map((o) => o.trim());
  const evidence: Record<string, { scores: Record<string, number>; objections: Record<string, string> }> = {};
  for (const a of AGENTS) {
    const scores: Record<string, number> = {};
    const objections: Record<string, string> = {};
    d.notes[a].forEach((n, i) => {
      if (n.rating.trim() !== "") scores[names[i]] = Number(n.rating) / 10;
      if (n.against.trim()) objections[names[i]] = n.against.trim();
    });
    evidence[a] = { scores, objections };
  }
  return { question: d.question.trim(), options: names, evidence };
}
