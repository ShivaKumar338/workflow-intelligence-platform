"use client";

import { api } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { Bell, Loader2, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useDeferredValue, useEffect, useState } from "react";

type SearchResult = {
  employees: Array<{ user_id: string; email: string; full_name: string; title: string }>;
  tasks: Array<{
    id: string;
    title: string;
    project_id: string;
    status: string;
  }>;
  projects: Array<{ id: string; name: string; status: string }>;
};

type NotificationRow = {
  id: string;
  kind: string;
  title: string;
  body: string;
  read: boolean;
  project_id: string | null;
  created_at: string;
};

export function DashboardTopNav() {
  const router = useRouter();
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const dq = useDeferredValue(q.trim());

  const { data: searchData, isFetching } = useQuery({
    queryKey: ["global-search", dq],
    queryFn: async () => {
      const { data } = await api.get<SearchResult>("/search", { params: { q: dq } });
      return data;
    },
    enabled: dq.length >= 2,
  });

  const { data: unread } = useQuery({
    queryKey: ["notifications-unread"],
    queryFn: async () => {
      const { data } = await api.get<{ count: number }>("/notifications/unread-count");
      return data.count;
    },
    refetchInterval: 20_000,
  });

  const { data: notifications } = useQuery({
    queryKey: ["notifications"],
    queryFn: async () => {
      const { data } = await api.get<NotificationRow[]>("/notifications", {
        params: { limit: 25 },
      });
      return data;
    },
  });

  const markRead = useMutation({
    mutationFn: async (id: string) => {
      await api.patch(`/notifications/${id}/read`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-unread"] });
    },
  });

  const markAll = useMutation({
    mutationFn: async () => {
      await api.post("/notifications/mark-all-read");
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-unread"] });
    },
  });

  useEffect(() => {
    const handler = () => {
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["notifications-unread"] });
    };
    window.addEventListener("flowintel:prd-notification", handler);
    return () => window.removeEventListener("flowintel:prd-notification", handler);
  }, [qc]);

  const showResults = dq.length >= 2 && searchData;

  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-slate-950/80 px-4 py-3 backdrop-blur-xl md:px-8">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <Input
            placeholder="Search projects, tasks, people…"
            className="pl-10"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
          {isFetching && dq.length >= 2 && (
            <Loader2 className="absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 animate-spin text-indigo-400" />
          )}
          {showResults && (
            <div className="absolute left-0 right-0 top-full z-40 mt-2 max-h-80 overflow-auto rounded-xl border border-white/10 bg-slate-950/95 p-2 shadow-2xl shadow-black/40">
              {searchData.projects?.length ? (
                <div className="mb-2">
                  <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    Projects
                  </div>
                  {searchData.projects.map((p) => (
                    <Link
                      key={p.id}
                      href={`/dashboard/projects/${p.id}`}
                      className="block rounded-lg px-3 py-2 text-sm text-white hover:bg-white/10"
                    >
                      {p.name}
                    </Link>
                  ))}
                </div>
              ) : null}
              {searchData.tasks?.length ? (
                <div className="mb-2">
                  <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    Tasks
                  </div>
                  {searchData.tasks.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      className="block w-full rounded-lg px-3 py-2 text-left text-sm text-slate-200 hover:bg-white/10"
                      onClick={() =>
                        router.push(`/dashboard/projects/${t.project_id}`)
                      }
                    >
                      {t.title}{" "}
                      <span className="text-xs text-slate-500">({t.status})</span>
                    </button>
                  ))}
                </div>
              ) : null}
              {searchData.employees?.length ? (
                <div>
                  <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    People
                  </div>
                  {searchData.employees.map((e) => (
                    <Link
                      key={e.user_id}
                      href="/dashboard/employees"
                      className="block rounded-lg px-3 py-2 text-sm text-slate-200 hover:bg-white/10"
                    >
                      <span className="text-white">{e.full_name}</span>
                      <span className="ml-2 text-xs text-slate-500">{e.email}</span>
                    </Link>
                  ))}
                </div>
              ) : null}
              {dq.length >= 2 &&
                !isFetching &&
                !searchData?.projects?.length &&
                !searchData?.tasks?.length &&
                !searchData?.employees?.length && (
                  <p className="px-3 py-4 text-center text-sm text-slate-500">
                    No matches.
                  </p>
                )}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2">
          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <Button variant="ghost" className="relative h-10 w-10 rounded-full p-0">
                <Bell className="h-5 w-5 text-slate-300" />
                {(unread ?? 0) > 0 && (
                  <span className="absolute right-1 top-1 h-2 w-2 rounded-full bg-indigo-500 ring-2 ring-slate-950" />
                )}
              </Button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                className="z-50 w-80 rounded-xl border border-white/10 bg-slate-950/95 p-2 shadow-2xl backdrop-blur-xl"
                sideOffset={8}
                align="end"
              >
                <div className="flex items-center justify-between px-2 py-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Notifications
                  </span>
                  {(notifications?.filter((n) => !n.read).length ?? 0) > 0 && (
                    <button
                      type="button"
                      className="text-xs text-indigo-300 hover:underline"
                      onClick={() => markAll.mutate()}
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 space-y-1 overflow-auto">
                  {(notifications ?? []).map((n) => (
                    <DropdownMenu.Item
                      key={n.id}
                      className="cursor-pointer rounded-lg px-2 py-2 outline-none focus:bg-white/10"
                      onSelect={(e) => {
                        e.preventDefault();
                        if (!n.read) markRead.mutate(n.id);
                        if (n.project_id) {
                          router.push(`/dashboard/projects/${n.project_id}`);
                        }
                      }}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-sm font-medium text-white">{n.title}</div>
                          <div className="line-clamp-2 text-xs text-slate-500">{n.body}</div>
                        </div>
                        {!n.read && (
                          <Badge variant="default" className="shrink-0">
                            New
                          </Badge>
                        )}
                      </div>
                    </DropdownMenu.Item>
                  ))}
                  {!notifications?.length && (
                    <p className="px-2 py-6 text-center text-xs text-slate-500">
                      You&apos;re all caught up.
                    </p>
                  )}
                </div>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </div>
      </div>
    </header>
  );
}
