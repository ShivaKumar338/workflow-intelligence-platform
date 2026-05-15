"use client";

import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import Link from "next/link";

export default function DashboardHome() {
  const role = useAuthStore((s) => s.user?.role);
  const { data, isLoading } = useQuery({
    queryKey: ["analytics-summary"],
    queryFn: async () => {
      const { data: d } = await api.get<{
        tasks_total: number;
        tasks_done: number;
        tasks_delayed: number;
        active_tasks: number;
        team_efficiency: number;
        ai_confidence_avg: number;
        leaderboard: Array<{
          user_id: string;
          productivity: number;
          collaboration: number;
          ai_confidence: number;
        }>;
      }>("/analytics/summary");
      return d;
    },
    enabled: role === "manager" || role === "admin",
  });

  const { data: meStats, isLoading: meLoading } = useQuery({
    queryKey: ["analytics-me"],
    queryFn: async () => {
      const { data: d } = await api.get<{
        productivity_score?: number;
        tasks_assigned?: number;
        tasks_done?: number;
        active_tasks?: number;
        ai_confidence_score?: number;
        message?: string;
      }>("/analytics/me");
      return d;
    },
    enabled: role === "employee",
  });

  const stats =
    role === "employee"
      ? [
          {
            label: "My productivity",
            value:
              meStats?.productivity_score != null
                ? meStats.productivity_score.toFixed(0)
                : "—",
            tone: "from-indigo-500/30",
          },
          {
            label: "Active tasks",
            value: meStats?.active_tasks ?? "—",
            tone: "from-amber-500/25",
          },
          {
            label: "Done",
            value: meStats?.tasks_done ?? "—",
            tone: "from-emerald-500/30",
          },
          {
            label: "AI confidence",
            value:
              meStats?.ai_confidence_score != null
                ? meStats.ai_confidence_score.toFixed(0)
                : "—",
            tone: "from-violet-500/25",
          },
        ]
      : [
          {
            label: "Active tasks",
            value: data?.active_tasks ?? "—",
            tone: "from-sky-500/30",
          },
          {
            label: "Tracked tasks",
            value: data?.tasks_total ?? "—",
            tone: "from-indigo-500/25",
          },
          {
            label: "Completed",
            value: data?.tasks_done ?? "—",
            tone: "from-emerald-500/30",
          },
          {
            label: "Delayed",
            value: data?.tasks_delayed ?? "—",
            tone: "from-rose-500/30",
          },
          {
            label: "Team efficiency",
            value:
              data?.team_efficiency != null ? data.team_efficiency.toFixed(1) : "—",
            tone: "from-cyan-500/25",
          },
          {
            label: "AI confidence (avg)",
            value:
              data?.ai_confidence_avg != null
                ? data.ai_confidence_avg.toFixed(1)
                : "—",
            tone: "from-violet-500/30",
          },
        ];

  return (
    <div className="space-y-10">
      <div>
        <h1 className="text-3xl font-semibold tracking-tight text-white">
          Workflow intelligence
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-400">
          Ingest requirements with Gemini, auto-generate DAG stages, compare AI-ranked
          squads, and drive approvals with live WebSocket updates.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {stats.map((s, i) => (
          <motion.div
            key={s.label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }}
          >
            <Card className={`bg-gradient-to-br ${s.tone} to-slate-950/40`}>
              <CardHeader>
                <CardDescription>{s.label}</CardDescription>
                <CardTitle className="text-3xl tabular-nums">
                  {(role === "employee" ? meLoading : isLoading) ? "…" : s.value}
                </CardTitle>
              </CardHeader>
            </Card>
          </motion.div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Launch a new initiative</CardTitle>
            <CardDescription>
              Upload PDF / DOCX / TXT or paste notes. We extract tasks, skills, mini PRD,
              and a dependency-aware DAG.
            </CardDescription>
          </CardHeader>
          <Link
            href="/dashboard/projects/new"
            className="mx-6 mb-6 inline-flex rounded-xl bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400"
          >
            Start intake →
          </Link>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              {role === "employee" ? "Your signal" : "Leaderboard snapshot"}
            </CardTitle>
            <CardDescription>
              {role === "employee"
                ? "Personal throughput from the skill matrix."
                : "Productivity, collaboration, and AI confidence from the skill matrix."}
            </CardDescription>
          </CardHeader>
          <ul className="mx-6 mb-6 space-y-2 text-sm text-slate-300">
            {role === "employee" ? (
              <li className="rounded-lg border border-white/5 bg-white/5 px-3 py-2 text-slate-400">
                {meStats?.message ??
                  `Active tasks: ${meStats?.active_tasks ?? 0}. Tasks done: ${meStats?.tasks_done ?? 0}.`}
              </li>
            ) : (
              <>
                {(data?.leaderboard ?? []).slice(0, 5).map((row, idx) => (
                  <li
                    key={row.user_id}
                    className="flex items-center justify-between rounded-lg border border-white/5 bg-white/5 px-3 py-2"
                  >
                    <span className="text-slate-400">#{idx + 1}</span>
                    <span className="font-mono text-xs text-indigo-200">
                      {row.user_id.slice(0, 8)}…
                    </span>
                    <span className="text-emerald-300">
                      {row.productivity.toFixed(0)}
                    </span>
                  </li>
                ))}
                {!data?.leaderboard?.length && !isLoading && (
                  <li className="text-slate-500">No analytics yet.</li>
                )}
              </>
            )}
          </ul>
        </Card>
      </div>
    </div>
  );
}
