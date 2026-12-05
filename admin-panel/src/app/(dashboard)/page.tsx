"use client";

import { useEffect, useState } from "react";
import {
  Award,
  CheckCircle2,
  ClipboardCheck,
  Crown,
  Gift,
  Share2,
  TrendingUp,
  UserPlus,
  Users,
  Wallet,
} from "lucide-react";
import { apiRequest, DashboardStats } from "@/lib/api";
import { formatUzs } from "@/lib/format";
import { StatCard } from "@/components/StatCard";
import { DashboardCharts } from "@/components/DashboardCharts";

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest<DashboardStats>("/dashboard")
      .then(setStats)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
        {error}
      </div>
    );
  }

  if (!stats) {
    return (
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 8 }).map((_, i) => (
          <div
            key={i}
            className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
          />
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Boshqaruv paneli (Dashboard)
        </h1>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Platformaning jonli ko‘rsatkichlari, tushum va o‘quv faolligi
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Jami foydalanuvchilar"
          value={stats.total_users}
          subtitle={`Bugun yangi: +${stats.today_new_users} ta`}
          icon={<Users className="h-5 w-5" />}
          accent="indigo"
        />
        <StatCard
          title="Premium foydalanuvchilar"
          value={stats.active_premium_users}
          subtitle={`Pullik: ${stats.paid_premium_users} | Bonus: ${stats.bonus_premium_users}`}
          icon={<Crown className="h-5 w-5" />}
          accent="amber"
        />
        <StatCard
          title="Haqiqiy tushum"
          value={formatUzs(stats.total_real_revenue_uzs)}
          subtitle={
            stats.total_demo_revenue_uzs > 0
              ? `Demo rejim (alohida): ${formatUzs(stats.total_demo_revenue_uzs)}`
              : "Click va Payme tasdiqlangan to‘lovlari"
          }
          icon={<Wallet className="h-5 w-5" />}
          accent="emerald"
        />
        <StatCard
          title="Faol obunalar"
          value={stats.active_subscriptions}
          subtitle={`Bepul darslik olganlar: ${stats.free_course_claimers} ta`}
          icon={<CheckCircle2 className="h-5 w-5" />}
          accent="sky"
        />
        <StatCard
          title="Bugungi yangi a‘zolar"
          value={stats.today_new_users}
          subtitle="Oxirgi 24 soat ichida"
          icon={<UserPlus className="h-5 w-5" />}
          accent="violet"
        />
        <StatCard
          title="Referallar"
          value={stats.total_referrals}
          subtitle="Tasdiqlangan takliflar soni"
          icon={<Share2 className="h-5 w-5" />}
          accent="rose"
        />
        <StatCard
          title="Test natijalari"
          value={`${stats.average_test_score}%`}
          subtitle={`Jami urinishlar: ${stats.total_test_attempts} ta`}
          icon={<ClipboardCheck className="h-5 w-5" />}
          accent="indigo"
        />
        <StatCard
          title="Tugatilgan darslar"
          value={stats.total_lessons_completed}
          subtitle="O‘quvchilar tomonidan yakunlangan"
          icon={<Award className="h-5 w-5" />}
          accent="emerald"
        />
      </div>

      <DashboardCharts stats={stats} />

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Fanlar faolligi jadvali
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Eng ko‘p o‘qilayotgan fanlar va o‘quvchilar soni
            </p>
          </div>
          <div className="flex items-center gap-1.5 text-xs font-medium text-indigo-600 dark:text-indigo-400">
            <TrendingUp className="h-4 w-4" />
            <span>Jonli statistika</span>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-3 pr-4">Fan</th>
                <th className="py-3 px-4">Faol o‘quvchilar</th>
                <th className="py-3 pl-4">Tugatilgan darslar</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {stats.top_subjects.map((s) => (
                <tr key={s.subject_id}>
                  <td className="py-3 pr-4 font-semibold text-slate-900 dark:text-white">
                    <span className="mr-2">{s.icon}</span>
                    {s.subject_name}
                  </td>
                  <td className="py-3 px-4 text-slate-600 dark:text-slate-300">
                    {s.active_learners} kishi
                  </td>
                  <td className="py-3 pl-4 font-medium text-emerald-600 dark:text-emerald-400">
                    {s.completed_lessons} ta
                  </td>
                </tr>
              ))}
              {stats.top_subjects.length === 0 && (
                <tr>
                  <td colSpan={3} className="py-6 text-center text-slate-500">
                    Ma’lumot mavjud emas.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="flex items-center gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/60 p-4 text-xs text-indigo-900 dark:border-indigo-900/50 dark:bg-indigo-950/30 dark:text-indigo-200">
        <Gift className="h-5 w-5 shrink-0 text-indigo-600 dark:text-indigo-400" />
        <p>
          <strong>Eslatma:</strong> Haqiqiy tushumga faqat Click va Payme orqali tasdiqlangan
          pullik to‘lovlar kiritiladi. Demo rejimdagi to‘lovlar va referal bonuslari alohida hisobga olinadi.
        </p>
      </div>
    </div>
  );
}
