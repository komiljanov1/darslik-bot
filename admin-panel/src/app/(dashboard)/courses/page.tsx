"use client";

import React, { useEffect, useState } from "react";
import { Pencil, Plus, Search, Trash2 } from "lucide-react";
import { apiRequest, CourseItem, SubjectItem } from "@/lib/api";
import { Modal } from "@/components/Modal";

export default function CoursesPage() {
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [subjects, setSubjects] = useState<SubjectItem[]>([]);
  const [subjectFilter, setSubjectFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<CourseItem | null>(null);
  const [form, setForm] = useState({
    subject_id: 0,
    title: "",
    description: "",
    is_free: false,
    sort_order: 1,
    is_active: true,
  });

  const load = async () => {
    const [cData, sData] = await Promise.all([
      apiRequest<CourseItem[]>("/courses"),
      apiRequest<SubjectItem[]>("/subjects"),
    ]);
    setCourses(cData);
    setSubjects(sData);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      subject_id: subjects[0]?.id || 0,
      title: "",
      description: "",
      is_free: false,
      sort_order: 1,
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (c: CourseItem) => {
    setEditing(c);
    setForm({
      subject_id: c.subject_id,
      title: c.title,
      description: c.description,
      is_free: c.is_free,
      sort_order: c.sort_order,
      is_active: c.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editing) {
      await apiRequest(`/courses/${editing.id}`, {
        method: "PUT",
        body: JSON.stringify(form),
      });
    } else {
      await apiRequest("/courses", {
        method: "POST",
        body: JSON.stringify(form),
      });
    }
    setModalOpen(false);
    await load();
  };

  const handleDelete = async (id: number, title: string) => {
    if (!confirm(`«${title}» darsligini o‘chirmoqchimisiz?`)) return;
    await apiRequest(`/courses/${id}`, { method: "DELETE" });
    await load();
  };

  const filtered = courses.filter((c) => {
    if (subjectFilter !== "all" && String(c.subject_id) !== subjectFilter) return false;
    if (search && !c.title.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Darsliklarni boshqarish
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Har bir fan ostidagi darsliklarni yaratish va Premium / Bepul holatini sozlash
          </p>
        </div>
        <button
          onClick={openCreate}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          <span>Yangi darslik</span>
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <div className="relative min-w-[240px] flex-1 max-w-sm">
          <Search className="pointer-events-none absolute top-3 left-3.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Darslik nomi..."
            className="w-full rounded-xl border border-slate-200 bg-white py-2.5 pr-4 pl-10 text-sm outline-none dark:border-slate-800 dark:bg-slate-900"
          />
        </div>
        <select
          value={subjectFilter}
          onChange={(e) => setSubjectFilter(e.target.value)}
          className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <option value="all">Barcha fanlar</option>
          {subjects.map((s) => (
            <option key={s.id} value={s.id}>
              {s.icon} {s.name}
            </option>
          ))}
        </select>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <th className="p-4">Darslik</th>
              <th className="p-4">Fan</th>
              <th className="p-4">Tarif</th>
              <th className="p-4">Darslar / Test</th>
              <th className="p-4">Holat</th>
              <th className="p-4 text-right">Amallar</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {filtered.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                <td className="p-4">
                  <p className="font-semibold text-slate-900 dark:text-white">{c.title}</p>
                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{c.description}</p>
                </td>
                <td className="p-4 text-slate-700 dark:text-slate-300">{c.subject_name}</td>
                <td className="p-4">
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold ${
                      c.is_free
                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300"
                        : "bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300"
                    }`}
                  >
                    {c.is_free ? "Bepul (Hammaga)" : "Premium / 1 ta tanlov"}
                  </span>
                </td>
                <td className="p-4 text-xs text-slate-600 dark:text-slate-300">
                  {c.lessons_count} video • {c.tests_count} test
                </td>
                <td className="p-4">
                  <span
                    className={`text-xs font-semibold ${
                      c.is_active ? "text-emerald-600" : "text-slate-400"
                    }`}
                  >
                    {c.is_active ? "Faol" : "Yashirin"}
                  </span>
                </td>
                <td className="p-4 text-right">
                  <div className="inline-flex items-center gap-1">
                    <button
                      onClick={() => openEdit(c)}
                      className="rounded-lg p-1.5 text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-950/50"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(c.id, c.title)}
                      className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 dark:text-rose-400 dark:hover:bg-rose-950/50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <Modal
        open={modalOpen}
        title={editing ? "Darslikni tahrirlash" : "Yangi darslik yaratish"}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Fan</label>
            <select
              required
              value={form.subject_id}
              onChange={(e) => setForm({ ...form, subject_id: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.icon} {s.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Darslik nomi</label>
            <input
              type="text"
              required
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Tavsif</label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex flex-wrap gap-5">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.is_free}
                onChange={(e) => setForm({ ...form, is_free: e.target.checked })}
                className="h-4 w-4 rounded accent-emerald-600"
              />
              <span>Barcha uchun doimiy bepul</span>
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                className="h-4 w-4 rounded accent-indigo-600"
              />
              <span>Faol</span>
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm dark:border-slate-700"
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
