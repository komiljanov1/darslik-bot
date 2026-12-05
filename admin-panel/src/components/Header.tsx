"use client";

import { LogOut, Menu, Moon, Sun, UserCheck } from "lucide-react";
import { AdminUser, clearToken } from "@/lib/api";
import { useTheme } from "./ThemeProvider";

export function Header({
  admin,
  onOpenSidebar,
}: {
  admin: AdminUser | null;
  onOpenSidebar: () => void;
}) {
  const { theme, toggleTheme } = useTheme();

  const handleLogout = () => {
    clearToken();
    window.location.href = "/login";
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/85 px-4 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          onClick={onOpenSidebar}
          className="rounded-xl p-2 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
          aria-label="Menyuni ochish"
        >
          <Menu className="h-5 w-5" />
        </button>
        <span className="hidden text-sm font-medium text-slate-500 dark:text-slate-400 sm:inline">
          Premium Telegram Ta’lim Platformasi
        </span>
      </div>

      <div className="flex items-center gap-2.5">
        <button
          onClick={toggleTheme}
          className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          title={theme === "dark" ? "Yorug‘ rejim" : "Tungi rejim"}
        >
          {theme === "dark" ? (
            <Sun className="h-4 w-4 text-amber-400" />
          ) : (
            <Moon className="h-4 w-4" />
          )}
        </button>

        {admin && (
          <div className="hidden items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800 sm:flex">
            <UserCheck className="h-4 w-4 text-emerald-500" />
            <div>
              <p className="font-semibold text-slate-800 dark:text-slate-100">
                {admin.full_name}
              </p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                @{admin.username} ({admin.role})
              </p>
            </div>
          </div>
        )}

        <button
          onClick={handleLogout}
          className="flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 dark:border-rose-900/60 dark:bg-rose-950/50 dark:text-rose-300 dark:hover:bg-rose-900/50"
        >
          <LogOut className="h-3.5 w-3.5" />
          <span>Chiqish</span>
        </button>
      </div>
    </header>
  );
}
