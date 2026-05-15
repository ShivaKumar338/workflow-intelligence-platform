"use client";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { WorkflowCanvas } from "@/components/workflow/workflow-canvas";
import { api, getWsUrl } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

type ProjectDetail = {
  id: string;
  name: string;
  description: string;
  status: string;
  mini_prd: Record<string, unknown> | null;
  ai_analysis: Record<string, unknown> | null;
  selected_team_rank: number | null;
  stages: Array<{
    id: string;
    name: string;
    status: string;
    order_index: number;
    position: { x: number; y: number };
  }>;
  tasks: Array<{
    id: string;
    title: string;
    description?: string;
    status: string;
    stage_id: string | null;
    assignee_id: string | null;
    required_skills?: string[];
  }>;
  members: Array<{
    user_id: string;
    email: string;
    full_name: string;
    role_label: string;
  }>;
};

type GraphPayload = {
  nodes: Array<{
    id: string;
    label: string;
    status: string;
    order_index: number;
    position: { x: number; y: number };
  }>;
  edges: Array<{ id: string; source: string; target: string }>;
  delayed_task_ids: string[];
};

export default function ProjectDetailPage() {
  const params = useParams();
  const id = params.id as string;
  const qc = useQueryClient();
  const token = useAuthStore((s) => s.token);
  const role = useAuthStore((s) => s.user?.role);
  const meId = useAuthStore((s) => s.user?.id);
  const canManage = role === "manager" || role === "admin";

  const [selectedStage, setSelectedStage] = useState<string | null>(null);
  const [newOpen, setNewOpen] = useState(false);
  const [ntTitle, setNtTitle] = useState("");
  const [ntDesc, setNtDesc] = useState("");
  const [ntStage, setNtStage] = useState("");
  const [ntSkills, setNtSkills] = useState("");
  const [selMembers, setSelMembers] = useState<Set<string>>(new Set());

  const { data: project, isLoading: loadingProject } = useQuery({
    queryKey: ["project", id],
    queryFn: async () => {
      const { data } = await api.get<ProjectDetail>(`/projects/${id}`);
      return data;
    },
  });

  useEffect(() => {
    if (!project?.members?.length) return;
    setSelMembers(new Set(project.members.map((m) => m.user_id)));
  }, [project?.id, project?.members]);

  const { data: graph, isLoading: loadingGraph } = useQuery({
    queryKey: ["workflow-graph", id],
    queryFn: async () => {
      const { data } = await api.get<GraphPayload>(`/projects/${id}/workflow-graph`);
      return data;
    },
  });

  const { data: teams } = useQuery({
    queryKey: ["team-suggestions", id],
    queryFn: async () => {
      const { data } = await api.get<{ teams: Array<Record<string, unknown>> }>(
        `/projects/${id}/team-suggestions`
      );
      return data;
    },
    enabled: !!project && canManage && project.selected_team_rank == null,
  });

  const invalidate = useCallback(() => {
    qc.invalidateQueries({ queryKey: ["project", id] });
    qc.invalidateQueries({ queryKey: ["workflow-graph", id] });
    qc.invalidateQueries({ queryKey: ["team-suggestions", id] });
  }, [qc, id]);

  const selectTeam = useMutation({
    mutationFn: async (team_rank: number) => {
      await api.post(`/projects/${id}/teams/select`, { team_rank });
    },
    onSuccess: invalidate,
  });

  const wfAction = useMutation({
    mutationFn: async ({
      action,
      stageId,
    }: {
      action: "start" | "submit" | "approve" | "reject";
      stageId: string;
    }) => {
      await api.post(`/workflow/projects/${id}/stages/${stageId}/${action}`);
    },
    onSuccess: invalidate,
  });

  const markTaskDone = useMutation({
    mutationFn: async (taskId: string) => {
      await api.patch(`/projects/${id}/tasks/${taskId}/status`, {
        status: "done",
      });
    },
    onSuccess: invalidate,
  });

  const createTask = useMutation({
    mutationFn: async (payload: {
      title: string;
      description: string;
      stage_id?: string;
      required_skills: string[];
    }) => {
      await api.post(`/projects/${id}/tasks`, payload);
    },
    onSuccess: () => {
      invalidate();
      setNewOpen(false);
      setNtTitle("");
      setNtDesc("");
      setNtSkills("");
      setNtStage("");
    },
  });

  const sendClarity = useMutation({
    mutationFn: async () => {
      if (!project?.members?.length) return;
      const allSelected =
        selMembers.size === project.members.length &&
        project.members.every((m) => selMembers.has(m.user_id));
      await api.post(`/projects/${id}/send-project-clarity`, {
        user_ids: allSelected ? [] : Array.from(selMembers),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-unread"] });
    },
  });

  useEffect(() => {
    if (!token || !id) return;
    const url = getWsUrl(id, token);
    const ws = new WebSocket(url);
    ws.onmessage = () => {
      invalidate();
    };
    return () => ws.close();
  }, [token, id, invalidate]);

  const selected = useMemo(
    () => project?.stages.find((s) => s.id === selectedStage),
    [project, selectedStage]
  );

  const sortedStages = useMemo(
    () => (project ? [...project.stages].sort((a, b) => a.order_index - b.order_index) : []),
    [project]
  );

  if (loadingProject || !project) {
    return <p className="text-slate-500">Loading project…</p>;
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-4 md:flex-row md:items-start">
        <div>
          <h1 className="text-3xl font-semibold text-white">{project.name}</h1>
          <p className="mt-2 max-w-3xl text-sm text-slate-400">{project.description}</p>
          <div className="mt-3 flex flex-wrap gap-2 text-xs text-slate-500">
            <span className="rounded-full border border-white/10 px-2 py-0.5">
              status: {project.status}
            </span>
            {project.selected_team_rank && (
              <span className="rounded-full border border-emerald-500/30 px-2 py-0.5 text-emerald-200">
                Team rank #{project.selected_team_rank} locked in
              </span>
            )}
          </div>
        </div>
        {canManage && (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" onClick={() => setNewOpen(true)}>
              New task
            </Button>
            <Dialog open={newOpen} onOpenChange={setNewOpen}>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Add task to board</DialogTitle>
                  <DialogDescription>
                    Manual tasks inherit the workflow stage for workload tracking.
                  </DialogDescription>
                </DialogHeader>
                <div className="grid gap-3 py-2">
                  <div>
                    <Label>Title</Label>
                    <Input
                      className="mt-1"
                      value={ntTitle}
                      onChange={(e) => setNtTitle(e.target.value)}
                    />
                  </div>
                  <div>
                    <Label>Description</Label>
                    <textarea
                      className="mt-1 min-h-[80px] w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none focus:ring-2 focus:ring-indigo-500/40"
                      value={ntDesc}
                      onChange={(e) => setNtDesc(e.target.value)}
                    />
                  </div>
                  <div>
                    <Label>Stage</Label>
                    <select
                      className="mt-1 w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white"
                      value={ntStage}
                      onChange={(e) => setNtStage(e.target.value)}
                    >
                      <option value="">First stage (default)</option>
                      {sortedStages.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <Label>Required skills (comma-separated)</Label>
                    <Input
                      className="mt-1"
                      placeholder="React, FastAPI, Machine Learning"
                      value={ntSkills}
                      onChange={(e) => setNtSkills(e.target.value)}
                    />
                  </div>
                  <Button
                    disabled={!ntTitle.trim() || createTask.isPending}
                    onClick={() =>
                      createTask.mutate({
                        title: ntTitle.trim(),
                        description: ntDesc,
                        stage_id: ntStage || undefined,
                        required_skills: ntSkills
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      })
                    }
                  >
                    {createTask.isPending ? "Saving…" : "Create task"}
                  </Button>
                </div>
              </DialogContent>
            </Dialog>
          </div>
        )}
      </div>

      {!project.selected_team_rank && canManage && teams?.teams?.length ? (
        <Card>
          <CardHeader>
            <CardTitle>AI team recommendations</CardTitle>
            <CardDescription>
              Matches PRD required skills to the employee skill matrix (synonym-aware).
            </CardDescription>
          </CardHeader>
          <div className="grid gap-4 px-6 pb-6 md:grid-cols-2">
            {teams.teams.map((t) => (
              <motion.div
                key={String(t.id)}
                layout
                className="rounded-2xl border border-white/10 bg-slate-950/50 p-4"
              >
                <div className="mb-2 flex items-center justify-between text-sm text-white">
                  <span>Option #{String(t.rank)}</span>
                  <span className="text-indigo-300">
                    score {String(t.efficiency_score)}
                  </span>
                </div>
                <ul className="space-y-1 text-xs text-slate-400">
                  {(t.members as Array<{ full_name: string; match_score?: number }>).map(
                    (m) => (
                      <li key={m.full_name}>
                        {m.full_name}{" "}
                        {m.match_score != null && (
                          <span className="text-slate-500">({m.match_score})</span>
                        )}
                      </li>
                    )
                  )}
                </ul>
                <Button
                  className="mt-3 w-full"
                  size="sm"
                  onClick={() => selectTeam.mutate(Number(t.rank))}
                  disabled={selectTeam.isPending}
                >
                  Assign this team & notify
                </Button>
              </motion.div>
            ))}
          </div>
        </Card>
      ) : null}

      {canManage && project.members.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Send project clarity</CardTitle>
            <CardDescription>
              Email the mini PRD and live task list via Resend. Select recipients (defaults
              to full team).
            </CardDescription>
          </CardHeader>
          <div className="space-y-3 px-6 pb-6">
            <div className="flex flex-wrap gap-2">
              {project.members.map((m) => (
                <label
                  key={m.user_id}
                  className="flex cursor-pointer items-center gap-2 rounded-lg border border-white/10 bg-white/5 px-3 py-2 text-xs text-slate-200"
                >
                  <input
                    type="checkbox"
                    checked={selMembers.has(m.user_id)}
                    onChange={() => {
                      setSelMembers((prev) => {
                        const n = new Set(prev);
                        if (n.has(m.user_id)) n.delete(m.user_id);
                        else n.add(m.user_id);
                        return n;
                      });
                    }}
                  />
                  <span>{m.full_name}</span>
                  <span className="text-slate-500">{m.email}</span>
                </label>
              ))}
            </div>
            <Button
              onClick={() => sendClarity.mutate()}
              disabled={sendClarity.isPending || selMembers.size === 0}
            >
              {sendClarity.isPending ? "Sending…" : "Send PRD & tasks to selected"}
            </Button>
            {sendClarity.isSuccess && (
              <p className="text-xs text-emerald-400">Email dispatch triggered.</p>
            )}
            {sendClarity.isError && (
              <p className="text-xs text-rose-300">
                Failed — configure RESEND_API_KEY or verify recipients are team members.
              </p>
            )}
          </div>
        </Card>
      )}

      <div className="grid gap-6 xl:grid-cols-[2fr_1fr]">
        <Card className="overflow-hidden p-0">
          <div className="border-b border-white/10 px-6 py-4">
            <CardTitle className="text-lg">Live DAG</CardTitle>
            <CardDescription>
              Green approved · pulsing blue in-progress · red blocked / rejected.
            </CardDescription>
          </div>
          {loadingGraph || !graph ? (
            <div className="p-6 text-slate-500">Preparing graph…</div>
          ) : (
            <WorkflowCanvas graph={graph} onNodeClick={setSelectedStage} />
          )}
        </Card>

        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Stage controls</CardTitle>
              <CardDescription>
                {selected
                  ? `${selected.name} — ${selected.status}`
                  : "Select a node in the DAG."}
              </CardDescription>
            </CardHeader>
            <div className="flex flex-col gap-2 px-6 pb-6">
              {!canManage && (
                <p className="text-xs text-slate-500">
                  Employees can submit completed stages for approval.
                </p>
              )}
              {selectedStage && (
                <>
                  {canManage && (
                    <>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          wfAction.mutate({ action: "start", stageId: selectedStage })
                        }
                      >
                        Start stage
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          wfAction.mutate({ action: "approve", stageId: selectedStage })
                        }
                      >
                        Approve
                      </Button>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          wfAction.mutate({ action: "reject", stageId: selectedStage })
                        }
                      >
                        Reject
                      </Button>
                    </>
                  )}
                  <Button
                    size="sm"
                    onClick={() =>
                      wfAction.mutate({ action: "submit", stageId: selectedStage })
                    }
                  >
                    Submit for approval
                  </Button>
                </>
              )}
            </div>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Mini PRD</CardTitle>
            </CardHeader>
            <pre className="max-h-64 overflow-auto px-6 pb-6 text-xs text-slate-300">
              {JSON.stringify(project.mini_prd, null, 2)}
            </pre>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Tasks</CardTitle>
            </CardHeader>
            <ul className="max-h-72 space-y-2 overflow-auto px-6 pb-6 text-sm text-slate-300">
              {project.tasks.map((t) => (
                <li
                  key={t.id}
                  className="flex flex-col gap-2 rounded-lg border border-white/5 bg-white/5 px-3 py-2 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="font-medium text-white">{t.title}</div>
                    {t.description ? (
                      <div className="text-xs text-slate-500">{t.description}</div>
                    ) : null}
                    <div className="text-xs text-slate-500">
                      {t.status}
                      {t.assignee_id && ` · owner ${t.assignee_id.slice(0, 6)}…`}
                      {t.required_skills?.length ? (
                        <span className="ml-1 text-indigo-300/90">
                          · {(t.required_skills || []).join(", ")}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  {meId &&
                    t.assignee_id === meId &&
                    t.status !== "done" &&
                    t.status !== "rejected" && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="shrink-0 self-start sm:self-auto"
                        onClick={() => markTaskDone.mutate(t.id)}
                        disabled={markTaskDone.isPending}
                      >
                        Mark done
                      </Button>
                    )}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
