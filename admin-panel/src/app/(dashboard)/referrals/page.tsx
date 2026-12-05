"use client";

import React, { useEffect, useState } from "react";
import { Award, Crown, Gift, Plus, Share2, XCircle } from "lucide-react";
import { apiRequest, ReferralOverview, UserItem } from "@/lib/api";
import { formatDateUz } from "@/lib/format";
import { StatCard } from "@/components/StatCard";
import { Modal } from "@/components/Modal";

export default function ReferralsPage() {
  const [overview, setOverview] = useState<ReferralOverview | null>(null);
  const [users, setUsers] = useState<UserItem[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    user_id: 0,
    reward_type: "premium_days",
    reward_value: 30,
    notes: "Faol referal uchun qo‘shimcha bonus",
  });

  const load = async () => {
    const [ov, us] = await Promise.all([
      apiRequest<ReferralOverview>("/referrals/overview"),
      apiRequest<UserItem[]>("/users?limit=200"),
    ]);
    setOverview(ov);
    setUsers(us);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const handleGrant = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/referrals/rewards/grant", {
      method: "POST",
      body: JSON.stringify(form),
    });
    setModalOpen(false);
    await load();
  };

  const handleRevoke = async (id: number) => {
    if (!confirm("Ushbu bonusni bekor qilasizmi?")) return;
    await apiRequest(`/referrals/rewards/${id}/revoke`, { method: "POST" });
    await load();
  };

  if (!overview) {
    return <p className="text-sm text-slate-500">Referal statistikasi yuklanmoqda...</p>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Referal tizimi boshqaruvi
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Takliflar statistikasi, eng faol taklif qiluvchilar va bonuslar tarixi
          </p>
        </div>
        <button
          onClick={() => {
            setForm({
              user_id: users[0]?.id || 0,
              reward_type: "premium_days",
              reward_value: 30,
              notes: "Faol referal uchun qo‘shimcha bonus",
            });
            setModalOpen(true);
          }}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          <span>Qo‘lda bonus berish</span>
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          title="Tasdiqlangan referallar"
          value={overview.qualified_referrals}
          subtitle={`Jami yozilganlar: ${overview.total_referrals}`}
          icon={<Share2 className="h-5 w-5" />}
          accent="indigo"
        />
        <StatCard
          title="Qo‘shimcha darslik (3+)"
          value={overview.bonus_extra_course_count}
          icon={<Gift className="h-5 w-5" />}
          accent="emerald"
        />
        <StatCard
          title="30 kunlik Premium (5+)"
          value={overview.bonus_premium_30d_count}
          icon={<Crown className="h-5 w-5" />}
          accent="amber"
        />
        <StatCard
          title="90 kunlik Premium (10+)"
          value={overview.bonus_premium_90d_count}
          icon={<Award className="h-5 w-5" />}
          accent="violet"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Eng faol taklif qiluvchilar
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
                  <th className="py-2">Foydalanuvchi</th>
                  <th className="py-2">Takliflar</th>
                  <th className="py-2">Bonuslar</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {overview.top_referrers.map((r) => (
                  <tr key={r.user_id}>
                    <td className="py-2.5">
                      <p className="font-semibold">{r.full_name}</p>
                      <p className="text-xs text-slate-500">ID: {r.telegram_id}</p>
                    </td>
                    <td className="py-2.5 font-bold text-indigo-600">{r.referral_count} ta</td>
                    <td className="py-2.5 text-emerald-600">{r.rewards_count} ta</td>
                  </tr>
                ))}
                {overview.top_referrers.length === 0 && (
                  <tr>
                    <td colSpan={3} className="py-6 text-center text-slate-500">
                      Hali referal takliflar qayd etilmagan.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Berilgan bonuslar tarixi
          </h3>
          <div className="space-y-2.5">
            {overview.recent_rewards.map((rw) => (
              <div
                key={rw.id}
                className="flex items-center justify-between rounded-xl border border-slate-100 p-3 text-xs dark:border-slate-800"
              >
                <div>
                  <p className="font-semibold text-slate-900 dark:text-white">
                    {rw.user_full_name} — {rw.reward_type} ({rw.reward_value})
                  </p>
                  <p className="text-slate-500">
                    {formatDateUz(rw.granted_at)} • {rw.notes}
                  </p>
                </div>
                {rw.status === "granted" ? (
                  <button
                    onClick={() => handleRevoke(rw.id)}
                    className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-rose-600 hover:bg-rose-50 dark:text-rose-400"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Bekor qilish
                  </button>
                ) : (
                  <span className="text-slate-400">Bekor qilingan</span>
                )}
              </div>
            ))}
            {overview.recent_rewards.length === 0 && (
              <p className="py-6 text-center text-sm text-slate-500">
                Bonuslar tarixi bo‘sh.
              </p>
            )}
          </div>
        </div>
      </div>

      <Modal
        open={modalOpen}
        title="Qo‘lda referal bonusi berish"
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleGrant} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Foydalanuvchi</label>
            <select
              required
              value={form.user_id}
              onChange={(e) => setForm({ ...form, user_id: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} ({u.telegram_id})
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold">Bonus turi</label>
              <select
                value={form.reward_type}
                onChange={(e) => setForm({ ...form, reward_type: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="premium_days">Premium kunlar</option>
                <option value="extra_free_course">Qo‘shimcha bepul darslik</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Miqdori (kun yoki dona)</label>
              <input
                type="number"
                min={1}
                value={form.reward_value}
                onChange={(e) => setForm({ ...form, reward_value: Number(e.target.value) })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Izoh</label>
            <input
              type="text"
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm dark:border-slate-700"
            >
              Bekor qilish
            </button>
            <button
              type="submit"
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
            >
              Berish
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
