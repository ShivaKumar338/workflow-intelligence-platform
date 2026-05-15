"use client";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";
import { motion } from "framer-motion";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

export default function RegisterPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setLoading(true);
    try {
      await api.post("/auth/register", {
        email,
        password,
        full_name: fullName,
        role: "manager",
      });
      const body = new URLSearchParams();
      body.append("username", email);
      body.append("password", password);
      const { data: tok } = await api.post<{ access_token: string }>(
        "/auth/login",
        body,
        { headers: { "Content-Type": "application/x-www-form-urlencoded" } }
      );
      const { data: me } = await api.get<{
        id: string;
        email: string;
        full_name: string;
        role: "admin" | "manager" | "employee";
      }>("/auth/me", {
        headers: { Authorization: `Bearer ${tok.access_token}` },
      });
      setSession(tok.access_token, me);
      router.push("/dashboard");
    } catch {
      setErr("Could not register (email may exist).");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden bg-slate-950 px-4">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_bottom,_var(--tw-gradient-stops))] from-violet-600/25 via-slate-950 to-slate-950" />
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative z-10 w-full max-w-md rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl backdrop-blur-2xl"
      >
        <div className="mb-8 space-y-2 text-center">
          <h1 className="text-2xl font-semibold text-white">Create manager</h1>
          <p className="text-sm text-slate-400">
            Managers can ingest requirements, run AI planning, and approve DAG
            stages.
          </p>
        </div>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">
              Full name
            </label>
            <input
              className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none ring-indigo-500/40 focus:ring-2"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">
              Email
            </label>
            <input
              className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none ring-indigo-500/40 focus:ring-2"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              type="email"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">
              Password (min 8)
            </label>
            <input
              type="password"
              className="w-full rounded-xl border border-white/10 bg-slate-950/60 px-3 py-2 text-sm text-white outline-none ring-indigo-500/40 focus:ring-2"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={8}
            />
          </div>
          {err && <p className="text-sm text-rose-300">{err}</p>}
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? "Creating…" : "Register & enter"}
          </Button>
        </form>
        <p className="mt-6 text-center text-xs text-slate-500">
          <Link href="/login" className="text-indigo-300 hover:underline">
            Back to login
          </Link>
        </p>
      </motion.div>
    </div>
  );
}
