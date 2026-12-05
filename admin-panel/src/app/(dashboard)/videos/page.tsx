"use client";

import React, { useEffect, useState } from "react";
import { Download, Film, Pencil, Plus, Trash2 } from "lucide-react";
import { apiRequest, CourseItem, LessonItem } from "@/lib/api";
import { Modal } from "@/components/Modal";

export default function VideosPage() {
  const [lessons, setLessons] = useState<LessonItem[]>([]);
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [courseFilter, setCourseFilter] = useState("all");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<LessonItem | null>(null);
  const [form, setForm] = useState({
    course_id: 0,
    title: "",
    description: "",
    order_num: 1,
    telegram_file_id: "",
    is_active: true,
  });

  const load = async () => {
    const [lData, cData] = await Promise.all([
      apiRequest<LessonItem[]>("/lessons"),
      apiRequest<CourseItem[]>("/courses"),
    ]);
    setLessons(lData);
    setCourses(cData);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm({
      course_id: courses[0]?.id || 0,
      title: "",
      description: "",
      order_num: 1,
      telegram_file_id: "",
      is_active: true,
    });
    setModalOpen(true);
  };

  const openEdit = (l: LessonItem) => {
    setEditing(l);
    setForm({
      course_id: l.course_id,
      title: l.title,
      description: l.description,
      order_num: l.order_num,
      telegram_file_id: l.telegram_file_id || "",
      is_active: l.is_active,
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      ...form,
      telegram_file_id: form.telegram_file_id.trim() || null,
    };
    if (editing) {
      await apiRequest(`/lessons/${editing.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      await apiRequest("/lessons", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    setModalOpen(false);
    await load();
  };

  const handleDelete = async (id: number, title: string) => {
    if (!confirm(`«${title}» darsini o‘chirmoqchimisiz?`)) return;
    await apiRequest(`/lessons/${id}`, { method: "DELETE" });
    await load();
  };

  const handleExportFileIds = async () => {
    const data = await apiRequest<unknown[]>("/lessons/file-ids/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "video_file_ids_backup.json";
    a.click();
    URL.revokeObjectURL(url);
  };

  const filtered = lessons.filter(
    (l) => courseFilter === "all" || String(l.course_id) === courseFilter
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Video darsliklar boshqaruvi
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Bot orqali yuborilgan video file_id lar, tartib raqamlari va dars tavsiflari
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleExportFileIds}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          >
            <Download className="h-4 w-4" />
            <span>file_id Eksport</span>
          </button>
          <button
            onClick={openCreate}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            <span>Dars qo‘shish</span>
          </button>
        </div>
      </div>

      <div className="flex items-start gap-3 rounded-2xl border border-sky-200 bg-sky-50/70 p-4 text-xs text-sky-900 dark:border-sky-900/50 dark:bg-sky-950/30 dark:text-sky-200">
        <Film className="h-5 w-5 shrink-0 text-sky-600 dark:text-sky-400" />
        <p>
          <strong>Telegram orqali video yuklash:</strong> Botda <code>/admin</code> buyrug‘ini yuboring va
          «Yangi video darslik yuklash» yoki «Mavjud darsga video biriktirish» orqali videoni tashlang —
          Telegram <code>file_id</code> avtomatik tarzda ushbu jadvalga saqlanadi!
        </p>
      </div>

      <select
        value={courseFilter}
        onChange={(e) => setCourseFilter(e.target.value)}
        className="rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm dark:border-slate-800 dark:bg-slate-900"
      >
        <option value="all">Barcha darsliklar ({lessons.length} ta dars)</option>
        {courses.map((c) => (
          <option key={c.id} value={c.id}>
            {c.subject_name} — {c.title}
          </option>
        ))}
      </select>

      <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <th className="p-4">#</th>
              <th className="p-4">Dars nomi</th>
              <th className="p-4">Darslik (Fan)</th>
              <th className="p-4">Telegram Video</th>
              <th className="p-4 text-right">Amallar</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {filtered.map((l) => (
              <tr key={l.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40">
                <td className="p-4 font-bold text-slate-500">{l.order_num}</td>
                <td className="p-4">
                  <p className="font-semibold text-slate-900 dark:text-white">{l.title}</p>
                  <p className="mt-0.5 line-clamp-1 text-xs text-slate-500">{l.description}</p>
                </td>
                <td className="p-4 text-xs text-slate-600 dark:text-slate-300">
                  <span className="font-medium text-slate-800 dark:text-slate-200">
                    {l.course_title}
                  </span>
                  <br />
                  {l.subject_name}
                </td>
                <td className="p-4">
                  {l.has_video ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
                      ✅ file_id biriktirilgan
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-700 dark:bg-amber-500/15 dark:text-amber-300">
                      ⏳ Video kutilmoqda
                    </span>
                  )}
                </td>
                <td className="p-4 text-right">
                  <div className="inline-flex items-center gap-1">
                    <button
                      onClick={() => openEdit(l)}
                      className="rounded-lg p-1.5 text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400"
                    >
                      <Pencil className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => handleDelete(l.id, l.title)}
                      className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 dark:text-rose-400"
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
        title={editing ? "Video darsni tahrirlash" : "Yangi dars qo‘shish"}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Darslik</label>
            <select
              required
              value={form.course_id}
              onChange={(e) => setForm({ ...form, course_id: Number(e.target.value) })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.subject_name} — {c.title}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-4 gap-3">
            <div className="col-span-3">
              <label className="mb-1 block text-xs font-semibold">Dars nomi</label>
              <input
                type="text"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div className="col-span-1">
              <label className="mb-1 block text-xs font-semibold">Tartibi</label>
              <input
                type="number"
                min={1}
                required
                value={form.order_num}
                onChange={(e) => setForm({ ...form, order_num: Number(e.target.value) })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Dars tavsifi</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">
              Telegram file_id (ixtiyoriy — bot /admin orqali avtomatik tushadi)
            </label>
            <input
              type="text"
              value={form.telegram_file_id}
              onChange={(e) => setForm({ ...form, telegram_file_id: e.target.value })}
              placeholder="BAACAgIAAxkBAA..."
              className="w-full rounded-xl border border-slate-200 px-3 py-2 font-mono text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="h-4 w-4 rounded accent-indigo-600"
            />
            <span>Faol</span>
          </label>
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
