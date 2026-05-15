"use client";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

export default function NewProjectPage() {
  const router = useRouter();
  const [notes, setNotes] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      const fd = new FormData();
      fd.append("requirements_notes", notes);
      if (file) fd.append("file", file);
      const { data } = await api.post<{ id: string }>("/projects/from-requirements", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      if (typeof window !== "undefined") {
        window.dispatchEvent(new Event("flowintel:prd-notification"));
      }
      router.push(`/dashboard/projects/${data.id}`);
    } catch {
      setErr("Could not analyze requirements. Check API and auth.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">AI requirement intake</h1>
        <p className="text-sm text-slate-400">
          Gemini extracts tasks, skills, milestones, mini PRD, and workflow stages. A DAG
          is generated instantly with dependency locks.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Upload & describe</CardTitle>
          <CardDescription>PDF, DOCX, or TXT plus optional narrative.</CardDescription>
        </CardHeader>
        <form onSubmit={onSubmit} className="space-y-4 px-6 pb-6">
          <textarea
            className="min-h-[140px] w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none ring-indigo-500/30 focus:ring-2"
            placeholder="Paste stakeholder notes, scope, constraints…"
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
            {loading ? "Analyzing…" : "Generate project & DAG"}
          </Button>
        </form>
      </Card>
    </div>
  );
}
