"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, ClipboardList, Pencil, Plus, Trash2 } from "lucide-react";
import {
  AnswerOptionItem,
  apiRequest,
  CourseItem,
  QuestionItem,
  TestItem,
} from "@/lib/api";
import { Modal } from "@/components/Modal";

const DEFAULT_OPTIONS: AnswerOptionItem[] = [
  { option_label: "A", option_text: "", is_correct: true },
  { option_label: "B", option_text: "", is_correct: false },
  { option_label: "C", option_text: "", is_correct: false },
  { option_label: "D", option_text: "", is_correct: false },
];

export default function TestsPage() {
  const [tests, setTests] = useState<TestItem[]>([]);
  const [courses, setCourses] = useState<CourseItem[]>([]);
  const [selectedTest, setSelectedTest] = useState<TestItem | null>(null);
  const [testModalOpen, setTestModalOpen] = useState(false);
  const [editingTest, setEditingTest] = useState<TestItem | null>(null);
  const [testForm, setTestForm] = useState({
    course_id: 0,
    title: "",
    description: "",
    pass_percentage: 60,
    is_active: true,
  });

  const [qModalOpen, setQModalOpen] = useState(false);
  const [editingQ, setEditingQ] = useState<QuestionItem | null>(null);
  const [qForm, setQForm] = useState({
    question_text: "",
    explanation: "",
    order_num: 1,
    options: DEFAULT_OPTIONS,
  });

  const load = async () => {
    const [tData, cData] = await Promise.all([
      apiRequest<TestItem[]>("/tests"),
      apiRequest<CourseItem[]>("/courses"),
    ]);
    setTests(tData);
    setCourses(cData);
  };

  const loadTestDetail = async (testId: number) => {
    const detail = await apiRequest<TestItem>(`/tests/${testId}`);
    setSelectedTest(detail);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const openCreateTest = () => {
    setEditingTest(null);
    setTestForm({
      course_id: courses[0]?.id || 0,
      title: "",
      description: "",
      pass_percentage: 60,
      is_active: true,
    });
    setTestModalOpen(true);
  };

  const openEditTest = (t: TestItem) => {
    setEditingTest(t);
    setTestForm({
      course_id: t.course_id,
      title: t.title,
      description: t.description,
      pass_percentage: t.pass_percentage,
      is_active: t.is_active,
    });
    setTestModalOpen(true);
  };

  const saveTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (editingTest) {
      await apiRequest(`/tests/${editingTest.id}`, {
        method: "PUT",
        body: JSON.stringify(testForm),
      });
    } else {
      await apiRequest("/tests", {
        method: "POST",
        body: JSON.stringify(testForm),
      });
    }
    setTestModalOpen(false);
    await load();
  };

  const deleteTest = async (id: number, title: string) => {
    if (!confirm(`«${title}» testini o‘chirmoqchimisiz?`)) return;
    await apiRequest(`/tests/${id}`, { method: "DELETE" });
    if (selectedTest?.id === id) setSelectedTest(null);
    await load();
  };

  const openAddQuestion = () => {
    if (!selectedTest) return;
    setEditingQ(null);
    setQForm({
      question_text: "",
      explanation: "",
      order_num: (selectedTest.questions?.length || 0) + 1,
      options: DEFAULT_OPTIONS.map((o) => ({ ...o })),
    });
    setQModalOpen(true);
  };

  const openEditQuestion = (q: QuestionItem) => {
    setEditingQ(q);
    setQForm({
      question_text: q.question_text,
      explanation: q.explanation || "",
      order_num: q.order_num,
      options: q.options.map((o) => ({ ...o })),
    });
    setQModalOpen(true);
  };

  const saveQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTest) return;
    const payload = {
      ...qForm,
      explanation: qForm.explanation.trim() || null,
    };
    if (editingQ) {
      await apiRequest(`/tests/questions/${editingQ.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
    } else {
      await apiRequest(`/tests/${selectedTest.id}/questions`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
    }
    setQModalOpen(false);
    await Promise.all([load(), loadTestDetail(selectedTest.id)]);
  };

  const deleteQuestion = async (qId: number) => {
    if (!selectedTest || !confirm("Savolni o‘chirmoqchimisiz?")) return;
    await apiRequest(`/tests/questions/${qId}`, { method: "DELETE" });
    await Promise.all([load(), loadTestDetail(selectedTest.id)]);
  };

  const setCorrectOption = (label: string) => {
    setQForm((prev) => ({
      ...prev,
      options: prev.options.map((o) => ({
        ...o,
        is_correct: o.option_label === label,
      })),
    }));
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
            Testlar va savollar boshqaruvi
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Har bir darslik uchun 4 variantli testlar va savollar bazasi
          </p>
        </div>
        <button
          onClick={openCreateTest}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          <span>Yangi test yaratish</span>
        </button>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-5">
          {tests.map((t) => {
            const active = selectedTest?.id === t.id;
            return (
              <div
                key={t.id}
                onClick={() => loadTestDetail(t.id)}
                className={`cursor-pointer rounded-2xl border p-4 transition ${
                  active
                    ? "border-indigo-500 bg-indigo-50/50 dark:border-indigo-500 dark:bg-indigo-950/30"
                    : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-slate-900 dark:text-white">
                      {t.title}
                    </h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {t.subject_name} • {t.course_title}
                    </p>
                  </div>
                  <div className="flex items-center gap-1" onClick={(e) => e.stopPropagation()}>
                    <button
                      onClick={() => openEditTest(t)}
                      className="rounded-lg p-1.5 text-indigo-600 hover:bg-indigo-100 dark:text-indigo-400 dark:hover:bg-indigo-900/40"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      onClick={() => deleteTest(t.id, t.title)}
                      className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-100 dark:text-rose-400 dark:hover:bg-rose-900/40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600 dark:text-slate-300">
                  <span>❓ {t.questions_count} savol</span>
                  <span>👥 {t.attempts_count} marta ishlangan</span>
                  <span>📊 O‘rtacha: {t.average_score}%</span>
                </div>
              </div>
            );
          })}
        </div>

        <div className="lg:col-span-7">
          {selectedTest ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4 dark:border-slate-800">
                <div>
                  <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                    {selectedTest.title}
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    O‘tish bali: {selectedTest.pass_percentage}% •{" "}
                    {selectedTest.questions?.length || 0} ta savol
                  </p>
                </div>
                <button
                  onClick={openAddQuestion}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                >
                  <Plus className="h-4 w-4" />
                  <span>Savol qo‘shish</span>
                </button>
              </div>

              <div className="space-y-4">
                {selectedTest.questions?.map((q, idx) => (
                  <div
                    key={q.id}
                    className="rounded-xl border border-slate-200 p-4 dark:border-slate-800"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-900 dark:text-white">
                        {idx + 1}. {q.question_text}
                      </p>
                      <div className="flex shrink-0 gap-1">
                        <button
                          onClick={() => openEditQuestion(q)}
                          className="rounded-lg p-1 text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => deleteQuestion(q.id)}
                          className="rounded-lg p-1 text-rose-600 hover:bg-rose-50 dark:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="mt-2.5 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                      {q.options.map((opt) => (
                        <div
                          key={opt.option_label}
                          className={`flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs ${
                            opt.is_correct
                              ? "bg-emerald-50 font-semibold text-emerald-800 dark:bg-emerald-500/15 dark:text-emerald-300"
                              : "bg-slate-50 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                          }`}
                        >
                          {opt.is_correct && (
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                          )}
                          <span>
                            <strong>{opt.option_label})</strong> {opt.option_text}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
                {(!selectedTest.questions || selectedTest.questions.length === 0) && (
                  <p className="py-8 text-center text-sm text-slate-500">
                    Hali savollar qo‘shilmagan. «Savol qo‘shish» tugmasini bosing.
                  </p>
                )}
              </div>
            </div>
          ) : (
            <div className="flex h-64 flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-white/50 text-slate-500 dark:border-slate-700 dark:bg-slate-900/50">
              <ClipboardList className="mb-2 h-8 w-8 opacity-50" />
              <p className="text-sm font-medium">
                Savollarni ko‘rish va tahrirlash uchun chapdan testni tanlang
              </p>
            </div>
          )}
        </div>
      </div>

      <Modal
        open={testModalOpen}
        title={editingTest ? "Testni tahrirlash" : "Yangi test yaratish"}
        onClose={() => setTestModalOpen(false)}
      >
        <form onSubmit={saveTest} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Darslik</label>
            <select
              required
              value={testForm.course_id}
              onChange={(e) =>
                setTestForm({ ...testForm, course_id: Number(e.target.value) })
              }
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.subject_name} — {c.title}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">Test nomi</label>
            <input
              type="text"
              required
              value={testForm.title}
              onChange={(e) => setTestForm({ ...testForm, title: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold">O‘tish foizi (%)</label>
            <input
              type="number"
              min={1}
              max={100}
              value={testForm.pass_percentage}
              onChange={(e) =>
                setTestForm({ ...testForm, pass_percentage: Number(e.target.value) })
              }
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setTestModalOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm dark:border-slate-700"
            >
              Bekor qilish
            </button>
            <button
              type="submit"
              className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
            >
              Saqlash
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={qModalOpen}
        title={editingQ ? "Savolni tahrirlash" : "Yangi savol qo‘shish (4 ta variant)"}
        onClose={() => setQModalOpen(false)}
        maxWidth="max-w-xl"
      >
        <form onSubmit={saveQuestion} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-semibold">Savol matni</label>
            <textarea
              rows={2}
              required
              value={qForm.question_text}
              onChange={(e) => setQForm({ ...qForm, question_text: e.target.value })}
              className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div className="space-y-2.5">
            <label className="block text-xs font-semibold">
              Javob variantlari (to‘g‘ri javobni belgilang):
            </label>
            {qForm.options.map((opt, idx) => (
              <div key={opt.option_label} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="correctOption"
                  checked={opt.is_correct}
                  onChange={() => setCorrectOption(opt.option_label)}
                  className="h-4 w-4 accent-emerald-600"
                />
                <span className="w-6 text-xs font-bold">{opt.option_label})</span>
                <input
                  type="text"
                  required
                  value={opt.option_text}
                  onChange={(e) => {
                    const updated = [...qForm.options];
                    updated[idx] = { ...opt, option_text: e.target.value };
                    setQForm({ ...qForm, options: updated });
                  }}
                  placeholder={`${opt.option_label} varianti`}
                  className="flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>
            ))}
          </div>

          <div className="grid grid-cols-4 gap-3">
            <div className="col-span-3">
              <label className="mb-1 block text-xs font-semibold">
                Izoh (ixtiyoriy — tahlilda chiqadi)
              </label>
              <input
                type="text"
                value={qForm.explanation}
                onChange={(e) => setQForm({ ...qForm, explanation: e.target.value })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div className="col-span-1">
              <label className="mb-1 block text-xs font-semibold">Tartibi</label>
              <input
                type="number"
                min={1}
                value={qForm.order_num}
                onChange={(e) => setQForm({ ...qForm, order_num: Number(e.target.value) })}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setQModalOpen(false)}
              className="rounded-xl border border-slate-200 px-4 py-2 text-sm dark:border-slate-700"
            >
              Bekor qilish
            </button>
            <button
              type="submit"
              className="rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white"
            >
              Saqlash
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
