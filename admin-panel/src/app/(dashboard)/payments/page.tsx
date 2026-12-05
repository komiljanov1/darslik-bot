"use client";

import { useCallback, useEffect, useState } from "react";
import { CreditCard, Search } from "lucide-react";
import { apiRequest, PaymentItem } from "@/lib/api";
import { formatDateUz, formatUzs } from "@/lib/format";

export default function PaymentsPage() {
  const [payments, setPayments] = useState<PaymentItem[]>([]);
  const [provider, setProvider] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [payStatus, setPayStatus] = useState<{
    click_configured: boolean;
    payme_configured: boolean;
    payment_demo_mode: boolean;
  } | null>(null);

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (provider) params.set("provider", provider);
    if (statusFilter) params.set("status", statusFilter);
    if (search.trim()) params.set("q", search.trim());
    apiRequest<PaymentItem[]>(`/payments?${params.toString()}`)
      .then(setPayments)
      .catch(console.error);
  }, [provider, statusFilter, search]);

  useEffect(() => {
    load();
    apiRequest<{
      click_configured: boolean;
      payme_configured: boolean;
      payment_demo_mode: boolean;
    }>("/system/payment-status")
      .then(setPayStatus)
      .catch(console.error);
  }, [load]);

  const statusBadge = (s: string) => {
    if (s === "paid")
      return "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300";
    if (s === "cancelled" || s === "failed")
      return "bg-rose-50 text-rose-700 dark:bg-rose-500/15 dark:text-rose-300";
    return "bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300";
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          To‘lovlar va tranzaksiyalar
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Click, Payme va sinov (demo) tranzaksiyalari tarixi
        </p>
      </div>

      {payStatus && (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="font-semibold">Click integratsiyasi</span>
            <span className={payStatus.click_configured ? "text-emerald-600 font-bold" : "text-amber-600 font-bold"}>
              {payStatus.click_configured ? "Ulangan" : "Kalit kutilmoqda"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="font-semibold">Payme integratsiyasi</span>
            <span className={payStatus.payme_configured ? "text-emerald-600 font-bold" : "text-amber-600 font-bold"}>
              {payStatus.payme_configured ? "Ulangan" : "Kalit kutilmoqda"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs dark:border-slate-800 dark:bg-slate-900">
            <span className="font-semibold">Demo (Test) rejimi</span>
            <span className={payStatus.payment_demo_mode ? "text-sky-600 font-bold" : "text-slate-500 font-bold"}>
              {payStatus.payment_demo_mode ? "Yoqilgan (alohida)" : "O‘chirilgan"}
            </span>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <div className="relative min-w-[220px] flex-1 max-w-sm">
          <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tranzaksiya ID yoki ism..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pr-4 pl-10 text-sm outline-none dark:border-slate-800 dark:bg-slate-900"
          />
        </div>
        <select
          value={provider}
          onChange={(e) => setProvider(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <option value="">Barcha provayderlar</option>
          <option value="click">Click</option>
          <option value="payme">Payme</option>
          <option value="demo">Demo (Test)</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <option value="">Barcha holatlar</option>
          <option value="paid">To‘langan (paid)</option>
          <option value="pending">Kutilmoqda (pending)</option>
          <option value="cancelled">Bekor qilingan</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800">
              <th className="p-4">Buyurtma ID</th>
              <th className="p-4">Foydalanuvchi</th>
              <th className="p-4">Tizim</th>
              <th className="p-4">Summa</th>
              <th className="p-4">Holat</th>
              <th className="p-4">Sana</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {payments.map((p) => (
              <tr key={p.id}>
                <td className="p-4 font-mono text-xs">{p.merchant_trans_id}</td>
                <td className="p-4">
                  <p className="font-semibold">{p.user_full_name}</p>
                  <p className="text-xs text-slate-500">ID: {p.user_telegram_id}</p>
                </td>
                <td className="p-4 uppercase text-xs font-bold">
                  <span className="inline-flex items-center gap-1">
                    <CreditCard className="h-3.5 w-3.5" />
                    {p.provider} {p.is_demo ? "(TEST)" : ""}
                  </span>
                </td>
                <td className="p-4 font-semibold">{formatUzs(p.amount_uzs)}</td>
                <td className="p-4">
                  <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${statusBadge(p.status)}`}>
                    {p.status}
                  </span>
                </td>
                <td className="p-4 text-xs text-slate-500">
                  {formatDateUz(p.paid_at || p.created_at)}
                </td>
              </tr>
            ))}
            {payments.length === 0 && (
              <tr>
                <td colSpan={6} className="py-8 text-center text-slate-500">
                  Tranzaksiyalar topilmadi.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
