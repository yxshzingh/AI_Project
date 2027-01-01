// The static demo (`npm run build:demo`): recorded sessions instead of a server. Nothing here
// calls a model. Recordings are written by scripts/export_demo.py into web/demo/.
import type { ExperimentDetail, ExperimentSummary } from "./api";
import type { Catalog, ProviderOption, SessionSummary, StreamMessage } from "./types";

export const DEMO = import.meta.env.VITE_DEMO === "1";

export interface Recording extends SessionSummary {
  title: string;
  about: string;
}

const load = <T,>(path: string): Promise<T> =>
  fetch(`./${path}`).then((r) => {
    if (!r.ok) throw new Error(`Recording not found: ${path}`);
    return r.json() as Promise<T>;
  });

export const recordings = () => load<Recording[]>("sessions.json");

const noServer = () => Promise.reject(new Error("This is a recorded demo. Run the project to start new sessions."));

export const demoApi = {
  catalog: (): Promise<Catalog> => Promise.resolve({ benchmarks: [] }),
  providers: (): Promise<ProviderOption[]> => Promise.resolve([]),
  sessions: (): Promise<SessionSummary[]> => recordings(),
  start: (_body: Record<string, unknown>): Promise<SessionSummary> => noServer(),
  control: (_id: string, _action: "pause" | "resume" | "step" | "stop"): Promise<SessionSummary> => noServer(),
  experiments: () => load<ExperimentSummary[]>("experiments.json"),
  experiment: (name: string) => load<ExperimentDetail>(`experiments/${encodeURIComponent(name)}.json`),
};

/** How long to wait before showing a message, in ms: readable, whatever the recording's own pace. */
export function delayBefore(m: StreamMessage): number {
  if (m.type === "board") {
    if (m.event.kind === "message") return 1100;
    if (m.event.kind === "intervention") return 1600;
    if (m.event.kind === "status") return 500;
    return 60;
  }
  if (m.type === "cf") return m.kind === "cf.branch_start" ? 500 : 120;
  return 300;
}

/** Feed a recorded session to ``receive`` as if it were running. Returns a stop function. */
export function playDemo(id: string, receive: (m: StreamMessage) => void): () => void {
  let timer = 0;
  let stopped = false;
  load<StreamMessage[]>(`sessions/${encodeURIComponent(id)}.json`)
    .then((all) => {
      const next = (i: number) => {
        if (stopped || i >= all.length) return;
        timer = window.setTimeout(() => {
          receive(all[i]);
          next(i + 1);
        }, i === 0 ? 0 : delayBefore(all[i]));
      };
      next(0);
    })
    .catch((e) => {
      if (!stopped) receive({ type: "error", message: String(e instanceof Error ? e.message : e) });
    });
  return () => {
    stopped = true;
    window.clearTimeout(timer);
  };
}
