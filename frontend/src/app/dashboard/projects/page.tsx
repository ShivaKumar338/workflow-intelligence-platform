"use client";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

type ProjectRow = { id: string; name: string; status: string; created_at: string };

export default function ProjectsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [notes, setNotes] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["projects"],
    queryFn: async () => {
      const { data: rows } = await api.get<ProjectRow[]>("/projects");
      return rows;
    },
  });

  async function onQuickIntake(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("requirements_notes", notes);
      if (file) fd.append("file", file);
      const { data: created } = await api.post<{ id: string }>(
        "/projects/from-requirements",
        fd,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-unread"] });
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("flowintel:prd-notification"));
      }
      setNotes("");
      setFile(null);
      router.push(`/dashboard/projects/${created.id}`);
    } catch {
      setErr("Upload failed — check file type (PDF/DOCX/TXT), notes, and API.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Projects</h1>
          <p className="text-sm text-slate-400">
            Upload requirements here or use New intake. Gemini builds PRD, skills, tasks, and
            the DAG.
          </p>
        </div>
        <Link href="/dashboard/projects/new">
          <Button variant="outline">Full-screen intake</Button>
        </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Quick file upload</CardTitle>
          <CardDescription>
            PDF / DOCX / TXT — combined with notes and sent to Gemini for structured PRD +
            required skills.
          </CardDescription>
        </CardHeader>
        <form onSubmit={onQuickIntake} className="space-y-4 px-6 pb-6">
          <textarea
            className="min-h-[100px] w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none ring-indigo-500/30 focus:ring-2"
            placeholder="Paste context, goals, constraints…"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
          />
          <input
            type="file"
            accept=".pdf,.docx,.txt"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            className="text-sm text-slate-300 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-500 file:px-3 file:py-1.5 file:text-sm file:font-medium file:text-white"
          />
          {err && <p className="text-sm text-rose-300">{err}</p>}
          <Button type="submit" disabled={loading}>
            {loading ? "Analyzing…" : "Generate project"}
          </Button>
        </form>
      </Card>

      <div className="grid gap-4">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
          All projects
        </h2>
        {isLoading && <p className="text-slate-500">Loading…</p>}
        {data?.map((p) => (
          <Link key={p.id} href={`/dashboard/projects/${p.id}`}>
            <Card className="transition hover:border-indigo-500/40 hover:bg-white/[0.07]">
              <CardHeader className="flex flex-row items-center justify-between gap-4">
                <div>
                  <CardTitle>{p.name}</CardTitle>
                  <CardDescription>
                    Status:{" "}
                    <span className="text-indigo-200">{p.status}</span>
                  </CardDescription>
                </div>
                <span className="text-xs text-slate-500">
                  {new Date(p.created_at).toLocaleString()}
                </span>
              </CardHeader>
            </Card>
          </Link>
        ))}
        {!isLoading && !data?.length && (
          <Card>
            <CardHeader>
              <CardTitle>No projects yet</CardTitle>
              <CardDescription>Use the uploader above to create your first DAG.</CardDescription>
            </CardHeader>
          </Card>
        )}
      </div>
    </div>
  );
}
