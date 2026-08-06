import { useEffect, useState } from "react";
import { apiGet, apiPatch, ApiError } from "../lib/api";
import { ActionPlan, ActionTask, TaskStatus } from "../lib/types";
import { platformLabel } from "../lib/citationStyles";
import { AlertCircle, ChevronDown, ChevronRight, ExternalLink, Zap } from "lucide-react";

const TEAM_LABEL: Record<string, string> = { eng: "Engineering", content_team: "Content team" };
const PRIORITY_BADGE: Record<string, string> = {
  HIGH: "bg-red-50 text-red-700", MEDIUM: "bg-amber-50 text-amber-700", LOW: "bg-slate-100 text-slate-600",
};
const STATUS_CYCLE: Record<TaskStatus, TaskStatus> = { to_do: "in_progress", in_progress: "done", done: "to_do" };
const STATUS_LABEL: Record<TaskStatus, string> = { to_do: "To do", in_progress: "In progress", done: "Done" };
const STATUS_STYLE: Record<TaskStatus, string> = {
  to_do: "border-gray-300 text-ink-muted hover:bg-gray-50",
  in_progress: "border-brand/40 bg-brand/5 text-brand",
  done: "border-green-300 bg-green-50 text-green-700",
};

function TaskStatusButton({ status, onClick }: { status: TaskStatus; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      title="Click to advance: To do → In progress → Done"
      className={`shrink-0 rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${STATUS_STYLE[status]}`}
    >
      {STATUS_LABEL[status]}
    </button>
  );
}

function TaskRow({ task, onStatusChange }: { task: ActionTask; onStatusChange: (id: string, status: TaskStatus) => void }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded-lg border border-gray-100">
      <div className="flex items-center gap-2.5 px-3 py-2.5">
        <TaskStatusButton status={task.status} onClick={() => onStatusChange(task.id, STATUS_CYCLE[task.status])} />
        <button onClick={() => setOpen((v) => !v)} className="flex flex-1 items-center gap-2 text-left min-w-0">
          {open ? <ChevronDown size={13} className="shrink-0 text-ink-muted" /> : <ChevronRight size={13} className="shrink-0 text-ink-muted" />}
          <span className={`truncate text-sm ${task.status === "done" ? "text-ink-muted line-through" : "text-ink"}`}>
            {task.title}
          </span>
        </button>
        <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold ${PRIORITY_BADGE[task.priority]}`}>
          {task.priority}
        </span>
        <span className="w-14 shrink-0 text-right text-[11px] text-ink-muted tnum">{task.effortHours}h</span>
        <span className="w-16 shrink-0 text-right text-[11px] font-semibold text-brand tnum">+{task.scoreGain} pts</span>
      </div>
      {open && (
        <div className="border-t border-gray-100 px-3 py-3 pl-10">
          <p className="mb-2 text-xs leading-relaxed text-ink-muted">
            <span className="font-medium text-ink">Action: </span>{task.detail}
          </p>
          {task.affectedUrls.length > 0 && (
            <div className="mb-2">
              <p className="mb-1 text-[11px] font-medium text-ink">Where</p>
              <div className="flex flex-wrap gap-1.5">
                {task.affectedUrls.map((u) => (
                  <a key={u} href={u} target="_blank" rel="noreferrer"
                     className="flex items-center gap-1 rounded bg-brand/5 px-1.5 py-0.5 text-[10px] text-brand hover:underline">
                    {new URL(u).pathname || "/"} <ExternalLink size={9} />
                  </a>
                ))}
              </div>
            </div>
          )}
          {task.affectedPlatforms.length > 0 && (
            <p className="text-[11px] text-ink-muted">
              Affects: {task.affectedPlatforms.map(platformLabel).join(", ")}
            </p>
          )}
        </div>
      )}
    </li>
  );
}

export default function ActionPlanTab({ runId }: { runId: string }) {
  const [plan, setPlan] = useState<ActionPlan | null>(null);
  const [team, setTeam] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = async () => {
    setError("");
    try {
      const q = team ? `?team=${team}` : "";
      setPlan(await apiGet<ActionPlan>(`/geo-audit/${runId}/tasks${q}`));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load the action plan.");
    }
  };

  useEffect(() => { load(); }, [runId, team]); // eslint-disable-line react-hooks/exhaustive-deps

  const setStatus = async (taskId: string, status: TaskStatus) => {
    // Optimistic -- flip locally first so the button feels instant, reconcile after.
    setPlan((prev) => prev && {
      ...prev,
      groups: prev.groups.map((g) => ({ ...g, tasks: g.tasks.map((t) => t.id === taskId ? { ...t, status } : t) })),
      startHere: prev.startHere.map((t) => t.id === taskId ? { ...t, status } : t),
    });
    try {
      await apiPatch(`/geo-audit/tasks/${taskId}`, { status, runId });
    } catch {
      /* best-effort; next load() reconciles */
    } finally {
      load();
    }
  };

  if (error) {
    return (
      <div role="alert" className="flex items-center gap-2 rounded-card border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
        <AlertCircle size={15} /> {error}
      </div>
    );
  }

  if (!plan) {
    return (
      <div className="space-y-4" aria-busy="true">
        {[80, 160, 240].map((h) => (
          <div key={h} className="animate-pulse rounded-card border border-gray-100 bg-surface shadow-card" style={{ height: h }} />
        ))}
      </div>
    );
  }

  if (plan.totalTasks === 0) {
    return (
      <div className="rounded-card border border-gray-100 bg-surface p-10 text-center shadow-card">
        <p className="text-sm text-ink-muted">No open issues — nothing to schedule.</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header stats */}
      <section className="rounded-card border border-gray-100 bg-surface p-5 shadow-card">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-ink">Action plan</h3>
            <p className="text-xs text-ink-muted">Hand each section to the right team. One click to update status.</p>
          </div>
          <div className="flex flex-wrap gap-4 text-xs text-ink-muted">
            <span>Open tasks: <strong className="text-ink tnum">{plan.openTasks}</strong></span>
            <span>Total effort: <strong className="text-ink tnum">~{plan.totalEffortHours}h</strong></span>
            <span>Potential gain: <strong className="text-brand tnum">+{plan.potentialScoreGain} pts</strong> → <strong className="text-ink tnum">{plan.projectedScore}/100</strong></span>
          </div>
        </div>
        <div className="mb-1 flex items-center justify-between text-[11px] text-ink-muted">
          <span>{plan.doneTasks}/{plan.totalTasks} done</span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-gray-100">
          <div className="h-full rounded-full bg-green-500" style={{ width: `${plan.totalTasks ? (100 * plan.doneTasks) / plan.totalTasks : 0}%` }} />
        </div>
      </section>

      {/* Start here */}
      {plan.startHere.length > 0 && (
        <section className="rounded-card border-2 border-amber-300 bg-amber-50/40 p-5 shadow-card">
          <div className="mb-3 flex items-center gap-2">
            <Zap size={15} className="text-amber-600" />
            <h3 className="text-sm font-semibold text-ink">Start here — highest impact, lowest effort</h3>
          </div>
          <ul className="space-y-2">
            {plan.startHere.map((t) => (
              <TaskRow key={t.id} task={t} onStatusChange={setStatus} />
            ))}
          </ul>
        </section>
      )}

      {/* Team filter */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-xs text-ink-muted">Filter by team:</span>
        <button
          onClick={() => setTeam(null)}
          className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
            team === null ? "bg-brand text-white" : "bg-surface border border-gray-200 text-ink-muted hover:text-ink"
          }`}
        >
          All
        </button>
        {Object.entries(plan.teamCounts).map(([tm, count]) => (
          <button
            key={tm}
            onClick={() => setTeam(tm)}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
              team === tm ? "bg-brand text-white" : "bg-surface border border-gray-200 text-ink-muted hover:text-ink"
            }`}
          >
            {TEAM_LABEL[tm] ?? tm} <span className="tnum">{count}</span>
          </button>
        ))}
      </div>

      {/* Task groups */}
      {plan.groups.map((g) => (
        <section key={g.team} className="rounded-card border border-gray-100 bg-surface p-5 shadow-card">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-ink">{TEAM_LABEL[g.team] ?? g.team}</h3>
            <span className="text-xs text-ink-muted tnum">{g.completionPercent}% complete</span>
          </div>
          <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-gray-100">
            <div className="h-full rounded-full bg-brand" style={{ width: `${g.completionPercent}%` }} />
          </div>
          <ul className="space-y-2">
            {g.tasks.map((t) => <TaskRow key={t.id} task={t} onStatusChange={setStatus} />)}
          </ul>
        </section>
      ))}
    </div>
  );
}
