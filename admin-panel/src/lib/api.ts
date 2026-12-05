const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://localhost:8000/api/v1";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("edu_admin_token");
}

export function setToken(token: string): void {
  if (typeof window !== "undefined") {
    localStorage.setItem("edu_admin_token", token);
  }
}

export function clearToken(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem("edu_admin_token");
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && typeof window !== "undefined") {
    clearToken();
    if (!window.location.pathname.startsWith("/login")) {
      window.location.href = "/login";
    }
    throw new Error("Sessiya muddati tugagan. Qayta kiring.");
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || "Serverda xatolik yuz berdi.");
  }
  return data as T;
}

export interface AdminUser {
  id: number;
  username: string;
  full_name: string;
  role: string;
  telegram_id?: number | null;
  is_active: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface DashboardStats {
  total_users: number;
  today_new_users: number;
  active_premium_users: number;
  paid_premium_users: number;
  bonus_premium_users: number;
  free_course_claimers: number;
  total_real_revenue_uzs: number;
  total_demo_revenue_uzs: number;
  active_subscriptions: number;
  total_referrals: number;
  total_test_attempts: number;
  average_test_score: number;
  total_lessons_completed: number;
  daily_metrics: { date: string; new_users: number; revenue_uzs: number }[];
  top_subjects: {
    subject_id: number;
    subject_name: string;
    icon: string;
    active_learners: number;
    completed_lessons: number;
  }[];
}

export interface SubjectItem {
  id: number;
  name: string;
  slug: string;
  icon: string;
  description: string;
  image_url?: string | null;
  sort_order: number;
  is_active: boolean;
  courses_count: number;
  lessons_count: number;
}

export interface CourseItem {
  id: number;
  subject_id: number;
  subject_name: string;
  title: string;
  slug: string;
  description: string;
  is_free: boolean;
  sort_order: number;
  is_active: boolean;
  lessons_count: number;
  tests_count: number;
}

export interface LessonItem {
  id: number;
  course_id: number;
  course_title: string;
  subject_id?: number | null;
  subject_name: string;
  title: string;
  description: string;
  order_num: number;
  telegram_file_id?: string | null;
  telegram_file_unique_id?: string | null;
  backup_file_id?: string | null;
  duration_seconds?: number | null;
  is_active: boolean;
  has_video: boolean;
}

export interface AnswerOptionItem {
  id?: number;
  option_label: "A" | "B" | "C" | "D";
  option_text: string;
  is_correct: boolean;
}

export interface QuestionItem {
  id: number;
  test_id: number;
  question_text: string;
  explanation?: string | null;
  order_num: number;
  options: AnswerOptionItem[];
}

export interface TestItem {
  id: number;
  course_id: number;
  course_title: string;
  subject_name: string;
  title: string;
  description: string;
  pass_percentage: number;
  is_active: boolean;
  questions_count: number;
  attempts_count: number;
  average_score: number;
  questions?: QuestionItem[];
}

export interface UserItem {
  id: number;
  telegram_id: number;
  username?: string | null;
  full_name: string;
  free_course_id?: number | null;
  free_course_title?: string | null;
  extra_free_course_credits: number;
  is_premium: boolean;
  premium_source?: string | null;
  premium_started_at?: string | null;
  premium_expires_at?: string | null;
  completed_lessons_count: number;
  test_attempts_count: number;
  average_test_score: number;
  referrals_count: number;
  is_blocked: boolean;
  last_activity_at?: string | null;
  created_at: string;
}

export interface UserDetailItem extends UserItem {
  unlocked_course_titles: string[];
  recent_attempts: {
    id: number;
    test_id: number;
    test_title: string;
    total_questions: number;
    correct_answers: number;
    wrong_answers: number;
    score_percent: number;
    completed_at?: string | null;
  }[];
}

export interface ReferralOverview {
  total_referrals: number;
  qualified_referrals: number;
  total_rewards_granted: number;
  bonus_premium_30d_count: number;
  bonus_premium_90d_count: number;
  bonus_extra_course_count: number;
  top_referrers: {
    user_id: number;
    telegram_id: number;
    full_name: string;
    username?: string | null;
    referral_count: number;
    rewards_count: number;
  }[];
  recent_rewards: {
    id: number;
    user_id: number;
    user_full_name: string;
    user_telegram_id?: number | null;
    milestone_count: number;
    reward_type: string;
    reward_value: number;
    status: string;
    notes?: string | null;
    granted_at: string;
  }[];
}

export interface PaymentItem {
  id: number;
  user_id: number;
  user_full_name: string;
  user_telegram_id?: number | null;
  provider: string;
  amount_uzs: number;
  status: string;
  is_demo: boolean;
  merchant_trans_id: string;
  provider_trans_id?: string | null;
  paid_at?: string | null;
  cancelled_at?: string | null;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  target_audience: string;
  notification_type: string;
  status: string;
  total_recipients: number;
  sent_count: number;
  failed_count: number;
  created_at: string;
  sent_at?: string | null;
}

export interface AuditLogItem {
  id: number;
  actor_name: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  details?: Record<string, unknown> | null;
  ip_address?: string | null;
  created_at: string;
}

export { API_BASE };
