"use client";

import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import { useAuthStore } from "@/store/auth-store";
import { useQuery } from "@tanstack/react-query";
import { useDeferredValue, useState } from "react";

type EmployeeRow = {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  department: string;
  title: string;
  skills: Record<string, number>;
  years_experience: number;
  productivity_score: number;
  collaboration_score: number;
  ai_confidence_score: number;
  availability: string;
  active_workload: number;
};

function workloadVariant(n: number): "success" | "warning" | "danger" {
  if (n <= 2) return "success";
  if (n <= 5) return "warning";
  return "danger";
}

export default function EmployeesPage() {
  const role = useAuthStore((s) => s.user?.role);
  const [search, setSearch] = useState("");
  const dq = useDeferredValue(search.trim());

  const { data, isLoading, error } = useQuery({
    queryKey: ["employees", dq],
    queryFn: async () => {
      const { data: rows } = await api.get<EmployeeRow[]>("/employees", {
        params: dq ? { search: dq } : {},
      });
      return rows;
    },
    enabled: role === "manager" || role === "admin",
  });

  if (role === "employee") {
    return (
      <div className="rounded-2xl border border-white/10 bg-white/5 p-8 text-center text-slate-400">
        The workforce directory is available to managers and admins.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Workforce & skill matrix</h1>
        <p className="mt-1 text-sm text-slate-400">
          Search by name, email, title, or department. Skills use a 1–10 proficiency scale.
        </p>
      </div>
      <div className="max-w-md space-y-2">
        <Label htmlFor="emp-search">Search</Label>
        <Input
          id="emp-search"
          placeholder="e.g. React, Machine Learning, aria…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>
      {error && (
        <p className="text-sm text-rose-300">Could not load employees (check session).</p>
      )}
      {isLoading && <p className="text-slate-500">Loading roster…</p>}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead>Email</TableHead>
            <TableHead>Title</TableHead>
            <TableHead>Skills</TableHead>
            <TableHead>Workload</TableHead>
            <TableHead>Availability</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {(data ?? []).map((e) => (
            <TableRow key={e.id}>
              <TableCell>
                <div className="font-medium text-white">{e.full_name}</div>
                <div className="text-xs text-slate-500">{e.department}</div>
              </TableCell>
              <TableCell className="max-w-[200px] truncate text-xs text-slate-300">
                {e.email}
              </TableCell>
              <TableCell className="text-sm text-slate-300">{e.title}</TableCell>
              <TableCell>
                <div className="flex max-w-xs flex-wrap gap-1">
                  {Object.entries(e.skills || {})
                    .slice(0, 8)
                    .map(([k, v]) => (
                      <Badge key={k} variant="secondary" className="font-normal">
                        {k} · {v}
                      </Badge>
                    ))}
                  {Object.keys(e.skills || {}).length > 8 && (
                    <Badge variant="outline">
                      +{Object.keys(e.skills || {}).length - 8}
                    </Badge>
                  )}
                </div>
              </TableCell>
              <TableCell>
                <Badge variant={workloadVariant(e.active_workload)}>
                  {e.active_workload} active
                </Badge>
              </TableCell>
              <TableCell>
                <Badge
                  variant={
                    e.availability === "available"
                      ? "success"
                      : e.availability === "busy"
                        ? "warning"
                        : "secondary"
                  }
                >
                  {e.availability}
                </Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {!isLoading && !data?.length && (
        <p className="text-sm text-slate-500">No employees match this filter.</p>
      )}
    </div>
  );
}
