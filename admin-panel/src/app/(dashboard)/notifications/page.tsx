"use client";

import React, { useEffect, useState } from "react";
import { Send } from "lucide-react";
import { apiRequest, NotificationItem } from "@/lib/api";
import { formatDateUz } from "@/lib/format";

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [sending, setSending] = useState(false);
  const [form, setForm] = useState({
    title: "",
    message: "",
    target_audience: "all",
    notification_type: "announcement",
  });

  const load = () => {
    apiRequest<NotificationItem[]>("/notifications")
      .then(setItems)
      .catch(console.error);
  };

  useEffect(() => {
    load();
  }, []);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    try {
      await apiRequest("/notifications", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setForm({
        title: "",
        message: "",
        target_audience: "all",
        notification_type: "announcement",
      });
      load();
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          Xabarnomalar (Broadcast)
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Barcha foydalanuvchilarga yoki Premium obunachilarga ommaviy xabar yuborish
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleSend}
          className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5"
        >
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Yangi xabar yaratish
          </h3>

          <div>
            <label className="mb-1 block text-xs font-semibold">Auditoriya</label>
            <select
              value={form.target_audience}
              onChange={(e) => setForm({ ...form, target_audience: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="all">Barcha foydalanuvchilar</option>
              <option value="premium">Faqat Premium foydalanuvchilar</option>
              <option value="free">Faqat bepul foydalanuvchilar</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold">Xabar turi</label>
            <select
              value={form.notification_type}
              onChange={(e) => setForm({ ...form, notification_type: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="announcement">📢 Muhim e‘lon</option>
              <option value="new_course">🆕 Yangi darslik haqida</option>
              <option value="reminder">⏰ Eslatma</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold">Sarlavha</label>
            <input
              type="text"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Masalan: Yangi Matematika kursi qo‘shildi!"
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold">Xabar matni</label>
            <textarea
              rows={5}
              required
              value={form.message}
              onChange={(e) => setForm({ ...form, message: e.target.value })}
              placeholder="Xabar matnini kiriting..."
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <button
            type="submit"
            disabled={sending}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Send className="h-4 w-4" />
            <span>{sending ? "Yuborilmoqda..." : "Telegram orqali yuborish"}</span>
          </button>
        </form>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <h3 className="mb-4 text-sm font-bold text-slate-900 dark:text-white">
            Yuborilgan xabarlar tarixi
          </h3>
          <div className="space-y-3">
            {items.map((n) => (
              <div
                key={n.id}
                className="rounded-xl border border-slate-100 p-4 dark:border-slate-800"
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="font-bold text-slate-900 dark:text-white">{n.title}</p>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold uppercase dark:bg-slate-800">
                    {n.target_audience} • {n.status}
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {n.message}
                </p>
                <p className="mt-2 text-[11px] text-slate-400">
                  Qabul qiluvchilar: {n.total_recipients} • Yuborildi: {n.sent_count} • Xato:{" "}
                  {n.failed_count} • {formatDateUz(n.created_at)}
                </p>
              </div>
            ))}
            {items.length === 0 && (
              <p className="py-8 text-center text-sm text-slate-500">
                Hali xabarnomalar yuborilmagan.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
