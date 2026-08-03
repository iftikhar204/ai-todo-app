import { Bot, FileText, ShieldAlert, Wrench } from "lucide-react";
import { useState } from "react";

import { runAgent } from "@/api/agents";
import { ApiError } from "@/api/client";
import type { AgentResponse } from "@/types/todo";

const examples = ["Plan my Tuesday and save it as tuesday-plan.md", "Create a standup note for my open tasks", "Mark the task I just finished as done"];
const baseUrl = (import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000").replace(/\/$/, "");

export function Agent() {
  const [goal, setGoal] = useState(examples[0]);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [result, setResult] = useState<AgentResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!goal.trim()) return;
    setBusy(true); setError(null); setResult(null);
    try {
      setResult(await runAgent(goal.trim(), confirmDelete));
    } catch (cause) {
      setError(cause instanceof ApiError && cause.status === 503 ? "The agent needs GROQ_API_KEY configured on the backend." : cause instanceof Error ? cause.message : "The agent could not complete that request.");
    } finally { setBusy(false); }
  }

  return <div className="agent-page">
    <div className="page-header"><div><p className="eyebrow">PHASE 3 · GUARDED AGENT</p><h1>Build your day</h1><p className="muted">The assistant can read and update tasks, and create Markdown plans.</p></div></div>
    <section className="card agent-card">
      <form onSubmit={submit}>
        <label className="field-label" htmlFor="agent-goal">What should the agent do?</label>
        <textarea id="agent-goal" value={goal} onChange={(e) => setGoal(e.target.value)} maxLength={2000} rows={3} disabled={busy} />
        <div className="agent-controls">
          <label className="agent-confirm"><input type="checkbox" checked={confirmDelete} onChange={(e) => setConfirmDelete(e.target.checked)} disabled={busy} /> I explicitly confirm any requested deletion</label>
          <button className="btn btn--primary" disabled={busy || !goal.trim()}>{busy ? "Working…" : <><Bot size={16} /> Run agent</>}</button>
        </div>
      </form>
      <div className="agent-examples">{examples.map((example) => <button type="button" className="btn btn--ghost" key={example} onClick={() => setGoal(example)} disabled={busy}>{example}</button>)}</div>
    </section>
    {error && <div className="card agent-result agent-result--error">{error}</div>}
    {result && <section className="card agent-result">
      <div className="agent-answer"><Bot size={20} /><p>{result.answer}</p></div>
      {result.confirmation_required && <div className="agent-warning"><ShieldAlert size={18} /> Deletion was not run. Check the confirmation box only if you want to retry this specific request.</div>}
      {result.actions.length > 0 && <div className="agent-section"><h2><Wrench size={17} /> Agent activity</h2><ul className="agent-actions">{result.actions.map((action, index) => <li key={`${action.tool}-${index}`}><code>{action.tool}</code><span className={`agent-status agent-status--${action.status}`}>{action.status}</span><p>{action.result}</p></li>)}</ul></div>}
      {result.files.length > 0 && <div className="agent-section"><h2><FileText size={17} /> Generated files</h2>{result.files.map((file) => <a className="agent-file" href={`${baseUrl}${file.url}`} key={file.name} target="_blank" rel="noreferrer">{file.name}</a>)}</div>}
    </section>}
  </div>;
}
