"use client";

import { DashboardTopNav } from "@/components/dashboard/top-nav";
import { Button } from "@/components/ui/button";
import { useAuthStore } from "@/store/auth-store";
import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useMemo } from "react";

export default function DashboardLayout({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const token = useAuthStore((s) => s.token);
  const user = useAuthStore((s) => s.user);
  const role = user?.role;
  const clear = useAuthStore((s) => s.clear);

  const nav = useMemo(() => {
    const items = [
      { href: "/dashboard", label: "Overview" },
      { href: "/dashboard/projects", label: "Projects" },
      { href: "/dashboard/projects/new", label: "New intake" },
    ];
    if (role === "manager" || role === "admin") {
      items.splice(2, 0, { href: "/dashboard/employees", label: "Team" });
    }
    return items;
  }, [role]);

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  if (!token) return null;

  return (
    <div className="flex min-h-screen bg-slate-950 text-slate-100">
      <aside className="relative hidden w-64 flex-col border-r border-white/10 bg-slate-950/80 p-6 backdrop-blur-xl md:flex">
        <div className="mb-10">
          <div className="text-xs font-semibold uppercase tracking-[0.25em] text-indigo-300">
            FlowIntel
          </div>
          <div className="mt-2 text-lg font-semibold text-white">
            Command center
          </div>
          <div className="mt-1 truncate text-xs text-slate-500">{user?.email}</div>
        </div>
        <nav className="flex flex-1 flex-col gap-1">
          {nav.map((item) => {
            const active = pathname === item.href;
            return (
              <Link key={item.href} href={item.href}>
                <motion.span
                  layout
                  className={`block rounded-xl px-3 py-2 text-sm transition-colors ${
                    active
                      ? "bg-white/10 text-white"
                      : "text-slate-400 hover:bg-white/5 hover:text-slate-200"
                  }`}
                >
                  {item.label}
                </motion.span>
              </Link>
            );
          })}
        </nav>
        <Button
          variant="outline"
          className="mt-auto w-full"
          onClick={() => {
            clear();
            router.push("/login");
          }}
        >
          Log out
        </Button>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <DashboardTopNav />
        <main className="flex-1 overflow-auto">
          <AnimatePresence mode="wait">
            <motion.div
              key={pathname}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
              className="p-6 md:p-10"
            >
              {children}
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
