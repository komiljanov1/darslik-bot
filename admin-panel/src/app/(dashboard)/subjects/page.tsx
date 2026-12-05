"use client";

import React, { useEffect, useState } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { apiRequest, SubjectItem } from "@/lib/api";
import { Modal } from "@/components/Modal";

export default function SubjectsPage() {
  const [items, setItems] = useState<SubjectItem[]>([]);
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SubjectItem | null>(null);
  const [form, setForm] = useState({
    name: "",
    icon: "📚",
    description: "",
    image_url: "",
    sort_order: 1,
    is_active: true,
  });

  const load = () => {
    apiRequest<SubjectItem[]>("/subjects").then(setItems).catch(console.error);
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      name: "",
      icon: "📚",
      description: "",
      image_url: "",
      sort_order: items.length + 1,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (item: SubjectItem) => {
    setEditing(item);
    setForm({
      name: item.name,
      icon: item.icon,
      description: item.description,
      image_url: item.image_url || "",
      sort_order: item.sort_order,
      is_active: item.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      ...form,
      image_url: form.image_url.trim() || null,
    };
    if (editing) {
      await apiRequest(`/subjects/${editing.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      await apiRequest("/subjects", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    setModalOpen(false);
    load();
  };

  const handleDelete = async (id: number, name: string) => {
    if (!confirm(`«${name}» fanini va unga tegishli darsliklarni o‘chirmoqchimisiz?`)) return;
    await apiRequest(`/subjects/${id}`, { method: "DELETE" });
    load();
  };

  const filtered = items.filter((s) =>
    s.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Fanlarni boshqarish
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Platformadagi barcha fanlarni qo‘shish, tahrirlash va boshqarish
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          <span>Yangi fan qo‘shish</span>
        </button>
      </div>

      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Fan nomi bo‘yicha qidirish..."
          className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pr-4 pl-10 text-sm outline-none focus:border-indigo-500 dark:border-slate-800 dark:bg-slate-900"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {filtered.map((s) => (
          <div
            key={s.id}
            className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-3">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-2xl dark:bg-slate-800">
                    {s.icon}
                  </span>
                  <div>
                    <h3 className="font-bold text-slate-900 dark:text-white">
                      {s.name}
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Tartib: #{s.sort_order} • {s.courses_count} darslik • {s.lessons_count} video
                    </p>
                  </div>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                    s.is_active
                      ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {s.is_active ? "Faol" : "Nofaol"}
                </span>
              </div>
              <p className="mt-3 line-clamp-2 text-xs text-slate-600 dark:text-slate-300">
                {s.description || "Tavsif kiritilmagan."}
              </p>
            </div>

            <div className="mt-4 flex items-center justify-end gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
              <button
                onClick={() => openEdit(s)}
                className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-950/50"
              >
                <Pencil className="h-3.5 w-3.5" /> Tahrirlash
              </button>
              <button
                onClick={() => handleDelete(s.id, s.name)}
                className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
              >
                <Trash2 className="h-3.5 w-3.5" /> O‘chirish
              </button>
            </div>
          </div>
        ))}
      </div>

      <Modal
        open={modalOpen}
        title={editing ? "Fanni tahrirlash" : "Yangi fan qo‘shish"}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-4 gap-3">
            <div className="col-span-1">
              <label className="mb-1 block text-xs font-semibold">Belgi (Emoji)</label>
              <input
                type="text"
                value={form.icon}
                onChange={(e) => setForm({ ...form, icon: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-center text-lg dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div className="col-span-3">
              <label className="mb-1 block text-xs font-semibold">Fan nomi</label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Qisqacha tavsif</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-semibold">Rasm URL (ixtiyoriy)</label>
              <input
                type="url"
                value={form.image_url}
                onChange={(e) => setForm({ ...form, image_url: e.target.value })}
                placeholder="https://..."
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold">Tartib raqami</label>
              <input
                type="number"
                value={form.sort_order}
                onChange={(e) => setForm({ ...form, sort_order: Number(e.target.value) })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="h-4 w-4 rounded accent-indigo-600"
            />
            <span>Botda ko‘rsatilsin (Faol)</span>
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-medium dark:border-slate-700"
            >
              Bekor qilish
            </button>
            <button
              type="submit"
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Saqlash
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
