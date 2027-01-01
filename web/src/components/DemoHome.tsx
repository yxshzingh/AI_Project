import { useEffect, useState } from "react";
import { type Recording, recordings } from "../demo";
import { StatusBadge } from "./Badges";

/** Start page of the static demo: recorded sessions to watch. */
export function DemoHome({ onOpen }: { onOpen: (id: string) => void }) {
  const [list, setList] = useState<Recording[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    recordings().then(setList).catch((e: Error) => setError(e.message));
  }, []);
  return (
    <>
      <div className="intro">
        <h2>Watch three AI agents get stuck, and get unstuck</h2>
        <p>
          Each agent knows something the others don't. They argue on a shared board. When they deadlock, agents
          can replay the conversation with a different move and keep the one that would have worked. These are
          recordings, so nothing here calls a model.
        </p>
      </div>
      {error && <div className="alert">{error}</div>}
      <div className="roles">
        {list.map((r) => (
          <button key={r.id} className="role recording" onClick={() => onOpen(r.id)}>
            <div className="head"><strong>{r.title}</strong></div>
            <span>{r.question}</span>
            <span className="muted">{r.about}</span>
            {r.status && <StatusBadge status={r.status} />}
          </button>
        ))}
      </div>
    </>
  );
}
