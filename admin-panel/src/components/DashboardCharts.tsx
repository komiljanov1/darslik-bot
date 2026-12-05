"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { DashboardStats } from "@/lib/api";
import { formatUzs } from "@/lib/format";

export function DashboardCharts({ stats }: { stats: DashboardStats }) {
  return (
    <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            So‘nggi 14 kunlik o‘sish va haqiqiy tushum
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Yangi foydalanuvchilar va tasdiqlangan pullik to‘lovlar dinamikasi
          </p>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={stats.daily_metrics}>
              <defs>
                <linearGradient id="usersGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#6366f1" stopOpacity={0.35} />
                  <stop offset="95%" stopColor="#6366f1" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
              <XAxis dataKey="date" tick={{ fontSize: 11 }} stroke="#64748b" />
              <YAxis tick={{ fontSize: 11 }} stroke="#64748b" />
              <Tooltip
                contentStyle={{
                  borderRadius: "12px",
                  border: "1px solid #334155",
                  backgroundColor: "#0f172a",
                  color: "#f8fafc",
                  fontSize: "12px",
                }}
                formatter={(value, name) => {
                  if (name === "revenue_uzs") {
                    return [formatUzs(Number(value)), "Haqiqiy tushum"];
                  }
                  return [`${value} ta`, "Yangi foydalanuvchilar"];
                }}
              />
              <Area
                type="monotone"
                dataKey="new_users"
                stroke="#6366f1"
                strokeWidth={2.5}
                fillOpacity={1}
                fill="url(#usersGrad)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Eng ko‘p o‘qilayotgan fanlar
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Tugatilgan darslar va faol o‘quvchilar soni bo‘yicha reyting
          </p>
        </div>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={stats.top_subjects} layout="vertical" margin={{ left: 16 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
              <XAxis type="number" tick={{ fontSize: 11 }} stroke="#64748b" />
              <YAxis
                type="category"
                dataKey="subject_name"
                width={100}
                tick={{ fontSize: 11 }}
                stroke="#64748b"
              />
              <Tooltip
                contentStyle={{
                  borderRadius: "12px",
                  border: "1px solid #334155",
                  backgroundColor: "#0f172a",
                  color: "#f8fafc",
                  fontSize: "12px",
                }}
                formatter={(value, name) => [
                  `${value} ta`,
                  name === "completed_lessons" ? "Tugatilgan darslar" : "Faol o‘quvchilar",
                ]}
              />
              <Bar dataKey="completed_lessons" fill="#10b981" radius={[0, 6, 6, 0]} />
              <Bar dataKey="active_learners" fill="#6366f1" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
