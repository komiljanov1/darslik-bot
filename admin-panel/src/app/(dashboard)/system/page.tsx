"use client";

import { useEffect, useState } from "react";
import { DatabaseBackup, Download, ShieldAlert } from "lucide-react";
import { API_BASE, apiRequest, AuditLogItem, getToken } from "@/lib/api";
import { formatBytes, formatDateUz } from "@/lib/format";

interface BackupFile {
  filename: string;
  size_bytes: number;
  modified_at: number;
}

export default function SystemPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [backups, setBackups] = useState<BackupFile[]>([]);
  const [creating, setCreating] = useState(false);

  const load = async () => {
    const [lData, bData] = await Promise.all([
      apiRequest<AuditLogItem[]>("/system/audit-logs"),
      apiRequest<BackupFile[]>("/system/backups"),
    ]);
    setLogs(lData);
    setBackups(bData);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const handleBackup = async () => {
    setCreating(true);
    try {
      await apiRequest("/system/backups", { method: "POST" });
      await load();
    } finally {
      setCreating(false);
    }
  };

  const handleDownload = async (filename: string) => {
    const token = getToken();
    const res = await fetch(`${API_BASE}/system/backups/${filename}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Audit loglar va Zaxira nusxa (Backup)
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Administrator harakatlari jurnali hamda ma’lumotlar va file_id zaxira nusxalari
          </p>
        </div>
        <button
          onClick={handleBackup}
          disabled={creating}
          className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-60"
        >
          <DatabaseBackup className="h-4 w-4" />
          <span>{creating ? "Yaratilmoqda..." : "Zaxira nusxa yaratish"}</span>
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Saqlangan zaxira fayllari
        </h3>
        <div className="space-y-2">
          {backups.map((b) => (
            <div
              key={b.filename}
              className="flex items-center justify-between rounded-xl border border-slate-100 px-4 py-2.5 text-xs dark:border-slate-800"
            >
              <div>
                <p className="font-mono font-semibold text-slate-800 dark:text-slate-200">
                  {b.filename}
                </p>
                <p className="text-slate-500">Hajmi: {formatBytes(b.size_bytes)}</p>
              </div>
              <button
                onClick={() => handleDownload(b.filename)}
                className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-3 py-1.5 font-semibold text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-200"
              >
                <Download className="h-3.5 w-3.5" /> Yuklab olish
              </button>
            </div>
          ))}
          {backups.length === 0 && (
            <p className="text-xs text-slate-500">Hozircha zaxira fayllari yaratilmagan.</p>
          )}
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-4 flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-indigo-600" />
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Xavfsizlik Audit Loglari
          </h3>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 uppercase text-slate-500 dark:border-slate-800">
                <th className="py-2.5 pr-4">Vaqt</th>
                <th className="py-2.5 pr-4">Ijrochi</th>
                <th className="py-2.5 pr-4">Amal</th>
                <th className="py-2.5 pr-4">Obyekt</th>
                <th className="py-2.5">IP manzil</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2.5 pr-4 text-slate-500">{formatDateUz(l.created_at)}</td>
                  <td className="py-2.5 pr-4 font-semibold">{l.actor_name}</td>
                  <td className="py-2.5 pr-4 font-mono text-indigo-600 dark:text-indigo-400">
                    {l.action}
                  </td>
                  <td className="py-2.5 pr-4">
                    {l.entity_type} {l.entity_id ? `#${l.entity_id}` : ""}
                  </td>
                  <td className="py-2.5 font-mono text-slate-500">{l.ip_address || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
