"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  CreditCard,
  Film,
  GraduationCap,
  Layers,
  Megaphone,
  ShieldCheck,
  Users,
  Gift,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/", label: "Boshqaruv paneli", icon: BarChart3 },
  { href: "/subjects", label: "Fanlar", icon: Layers },
  { href: "/courses", label: "Darsliklar", icon: BookOpen },
  { href: "/videos", label: "Video darslar", icon: Film },
  { href: "/tests", label: "Testlar", icon: ClipboardCheck },
  { href: "/users", label: "Foydalanuvchilar", icon: Users },
  { href: "/referrals", label: "Referal tizimi", icon: Gift },
  { href: "/payments", label: "To‘lovlar", icon: CreditCard },
  { href: "/notifications", label: "Xabarnomalar", icon: Megaphone },
  { href: "/system", label: "Audit va Zaxira", icon: ShieldCheck },
];

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 dark:border-slate-800 dark:bg-slate-900 lg:static lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                Darslik Edu
              </p>
              <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                Admin Ekotizim
              </p>
            </div>
          </Link>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800 lg:hidden"
            aria-label="Menyuni yopish"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/"
                ? pathname === "/"
                : pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onClose}
                className={`flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
          <p className="font-semibold text-slate-700 dark:text-slate-300">
            O‘zbekiston Ta’lim Platformasi
          </p>
          <p className="mt-0.5">v1.0 • Aiogram 3 + FastAPI</p>
        </div>
      </aside>
    </>
  );
}
