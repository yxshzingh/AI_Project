import { addOption, AGENTS, type AgentName, type Draft, MAX_OPTIONS, MIN_OPTIONS, type Note, removeOption } from "../decision";

/** Describe your own decision: the question, the options and what each agent privately knows. */
export function DecisionForm({ draft, onChange, cf, onToggleCf }: {
  draft: Draft;
  onChange: (d: Draft) => void;
  cf: string[];
  onToggleCf: (agent: string) => void;
}) {
  const setNote = (agent: AgentName, i: number, change: Partial<Note>) =>
    onChange({
      ...draft,
      notes: { ...draft.notes, [agent]: draft.notes[agent].map((n, k) => (k === i ? { ...n, ...change } : n)) },
    });
  const label = (i: number) => draft.options[i].trim() || `Option ${i + 1}`;
  return (
    <div className="decision">
      <label className="field">
        What needs deciding?
        <input type="text" maxLength={600} value={draft.question}
               onChange={(e) => onChange({ ...draft, question: e.target.value })} />
      </label>
      <div className="field">
        Options
        <div className="option-inputs">
          {draft.options.map((o, i) => (
            <span key={i} className="option-input">
              <input type="text" maxLength={60} value={o} aria-label={`Option ${i + 1}`} placeholder={`Option ${i + 1}`}
                     onChange={(e) => onChange({ ...draft, options: draft.options.map((x, k) => (k === i ? e.target.value : x)) })} />
              {draft.options.length > MIN_OPTIONS && (
                <button type="button" className="btn ghost" aria-label={`Remove ${label(i)}`}
                        onClick={() => onChange(removeOption(draft, i))}>×</button>
              )}
            </span>
          ))}
          {draft.options.length < MAX_OPTIONS && (
            <button type="button" className="btn" onClick={() => onChange(addOption(draft))}>Add option</button>
          )}
        </div>
      </div>
      <div>
        <h3>What does each agent know? <span className="muted" style={{ fontWeight: 400 }}>Only that agent sees it, until it says so on the board.</span></h3>
        <div className="roles" style={{ marginTop: 8 }}>
          {AGENTS.map((a) => (
            <fieldset key={a} className="role notes">
              <legend className="sr-only">{a}</legend>
              <div className="head"><strong>{a}</strong></div>
              {draft.options.map((_, i) => (
                <div key={i} className="note">
                  <span className="name">{label(i)}</span>
                  <input type="number" min={0} max={10} step={0.5} placeholder="0–10" value={draft.notes[a][i].rating}
                         aria-label={`${a}: rating of ${label(i)}, 0 to 10`}
                         onChange={(e) => setNote(a, i, { rating: e.target.value })} />
                  <input type="text" maxLength={300} placeholder="Reason to rule it out" value={draft.notes[a][i].against}
                         aria-label={`${a}: reason to rule out ${label(i)}`}
                         onChange={(e) => setNote(a, i, { against: e.target.value })} />
                </div>
              ))}
              <label className="check">
                <input type="checkbox" checked={cf.includes(a)} onChange={() => onToggleCf(a)} />
                can replay its own messages after a deadlock
              </label>
            </fieldset>
          ))}
        </div>
      </div>
    </div>
  );
}
