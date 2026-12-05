"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Ban, Crown, Eye, Search, ShieldOff } from "lucide-react";
import { apiRequest, UserDetailItem, UserItem } from "@/lib/api";
import { formatDateUz } from "@/lib/format";
import { Modal } from "@/components/Modal";

export default function UsersPage() {
  const [users, setUsers] = useState<UserItem[]>([]);
  const [search, setSearch] = useState("");
  const [premiumFilter, setPremiumFilter] = useState("all");
  const [detail, setDetail] = useState<UserDetailItem | null>(null);
  const [grantUser, setGrantUser] = useState<UserItem | null>(null);
  const [grantDays, setGrantDays] = useState(365);
  const [grantNotes, setGrantNotes] = useState("Admin tomonidan faollashtirildi");

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (search.trim()) params.set("q", search.trim());
    params.set("premium", premiumFilter);
    apiRequest<UserItem[]>(`/users?${params.toString()}`)
      .then(setUsers)
      .catch(console.error);
  }, [search, premiumFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const openDetail = async (id: number) => {
    const d = await apiRequest<UserDetailItem>(`/users/${id}`);
    setDetail(d);
  };

  const handleGrantPremium = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!grantUser) return;
    await apiRequest(`/users/${grantUser.id}/premium/grant`, {
      method: "POST",
      body: JSON.stringify({ days: grantDays, notes: grantNotes }),
    });
    setGrantUser(null);
    load();
  };

  const handleRevoke = async (u: UserItem) => {
    if (!confirm(`${u.full_name} ning Premium obunasini bekor qilasizmi?`)) return;
    await apiRequest(`/users/${u.id}/premium/revoke`, { method: "POST" });
    load();
  };

  const handleToggleBlock = async (u: UserItem) => {
    await apiRequest(`/users/${u.id}/block`, { method: "POST" });
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Foydalanuvchilar
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Telegram ID orqali qidirish, profilni ko‘rish va Premium obunalarni boshqarish
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative min-w-[260px] flex-1 max-w-md">
          <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Ism, @username yoki Telegram ID..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pr-4 pl-10 text-sm outline-none dark:border-slate-800 dark:bg-slate-900"
          />
        </div>
        <select
          value={premiumFilter}
          onChange={(e) => setPremiumFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <option value="all">Barcha foydalanuvchilar</option>
          <option value="active">Faol Premium</option>
          <option value="free">Oddiy (Premium emas)</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <th className="p-4">Foydalanuvchi</th>
              <th className="p-4">Telegram ID</th>
              <th className="p-4">Premium holati</th>
              <th className="p-4">Bepul darslik</th>
              <th className="p-4">O‘qish / Test</th>
              <th className="p-4 text-right">Amallar</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {users.map((u) => (
              <tr key={u.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                <td className="p-4">
                  <p className="font-semibold text-slate-900 dark:text-white">
                    {u.full_name} {u.is_blocked && <span className="text-xs text-rose-500">(Bloklangan)</span>}
                  </p>
                  <p className="text-xs text-slate-500">
                    {u.username ? `@${u.username}` : "username yo‘q"} • {formatDateUz(u.created_at, false)}
                  </p>
                </td>
                <td className="p-4 font-mono text-xs text-slate-700 dark:text-slate-300">
                  {u.telegram_id}
                </td>
                <td className="p-4">
                  {u.is_premium ? (
                    <div>
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
                        ⭐ Faol ({u.premium_source})
                      </span>
                      <p className="mt-0.5 text-[11px] text-slate-500">
                        gacha: {formatDateUz(u.premium_expires_at, false)}
                      </p>
                    </div>
                  ) : (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                      Oddiy
                    </span>
                  )}
                </td>
                <td className="p-4 text-xs text-slate-600 dark:text-slate-300">
                  {u.free_course_title || "Tanlanmagan"}
                </td>
                <td className="p-4 text-xs text-slate-600 dark:text-slate-300">
                  🎬 {u.completed_lessons_count} dars • 📝 {u.test_attempts_count} test ({u.average_test_score}%)
                </td>
                <td className="p-4 text-right">
                  <div className="inline-flex items-center gap-1">
                    <button
                      onClick={() => openDetail(u.id)}
                      title="Profilni ko‘rish"
                      className="rounded-lg p-1.5 text-sky-600 hover:bg-sky-50 dark:text-sky-400"
                    >
                      <Eye className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => {
                        setGrantUser(u);
                        setGrantDays(365);
                      }}
                      title="Premium berish / uzaytirish"
                      className="rounded-lg p-1.5 text-amber-600 hover:bg-amber-50 dark:text-amber-400"
                    >
                      <Crown className="h-4 w-4" />
                    </button>
                    {u.is_premium && (
                      <button
                        onClick={() => handleRevoke(u)}
                        title="Premiumni bekor qilish"
                        className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 dark:text-rose-400"
                      >
                        <ShieldOff className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      onClick={() => handleToggleBlock(u)}
                      title={u.is_blocked ? "Blokdan chiqarish" : "Bloklash"}
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <Ban className="h-4 w-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal
        open={!!detail}
        title="Foydalanuvchi profili"
        onClose={() => setDetail(null)}
        maxWidth="max-w-xl"
      >
        {detail && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 p-4 dark:bg-slate-800/70">
              <div>
                <p className="text-xs text-slate-500">Ism</p>
                <p className="font-semibold">{detail.full_name}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Telegram ID</p>
                <p className="font-mono font-semibold">{detail.telegram_id}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Premium holati</p>
                <p className="font-semibold">
                  {detail.is_premium ? `Faol (${detail.premium_source})` : "Faol emas"}
                </p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Referallar</p>
                <p className="font-semibold">{detail.referrals_count} ta</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Bepul darslik</p>
                <p className="font-semibold">{detail.free_course_title || "—"}</p>
              </div>
              <div>
                <p className="text-xs text-slate-500">Oxirgi faoliyat</p>
                <p className="font-semibold">{formatDateUz(detail.last_activity_at)}</p>
              </div>
            </div>

            {detail.unlocked_course_titles.length > 0 && (
              <div>
                <p className="mb-1 text-xs font-semibold text-slate-500">
                  Referal orqali ochilgan darsliklar:
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {detail.unlocked_course_titles.map((t) => (
                    <span
                      key={t}
                      className="rounded-lg bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <div>
              <p className="mb-2 text-xs font-semibold text-slate-500">
                So‘nggi test natijalari:
              </p>
              {detail.recent_attempts.length === 0 ? (
                <p className="text-xs text-slate-400">Hali test ishlanmagan.</p>
              ) : (
                <div className="space-y-1.5">
                  {detail.recent_attempts.map((a) => (
                    <div
                      key={a.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs dark:border-slate-800"
                    >
                      <span className="font-medium">{a.test_title}</span>
                      <span className="font-bold text-indigo-600 dark:text-indigo-400">
                        {a.correct_answers}/{a.total_questions} ({a.score_percent}%)
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      <Modal
        open={!!grantUser}
        title={`Premium berish / uzaytirish: ${grantUser?.full_name || ""}`}
        onClose={() => setGrantUser(null)}
      >
        <form onSubmit={handleGrantPremium} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Muddat (kunlarda)</label>
            <input
              type="number"
              min={1}
              max={3650}
              required
              value={grantDays}
              onChange={(e) => setGrantDays(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Izoh</label>
            <input
              type="text"
              value={grantNotes}
              onChange={(e) => setGrantNotes(e.target.value)}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setGrantUser(null)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm dark:border-slate-700"
            >
              Bekor qilish
            </button>
            <button
              type="submit"
              className="rounded-xl bg-amber-600 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-700"
            >
              Faollashtirish
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
