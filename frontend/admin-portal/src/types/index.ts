// ---------------------------------------------------------------------------
// User
// ---------------------------------------------------------------------------
export interface User {
  name: string;
  email: string;
  full_name: string;
  first_name: string;
  last_name: string;
  mobile_no: string | null;
  phone: string | null;
  user_image: string | null;
  bio: string | null;
  roles: string[];
  enabled: number;
  language: string;
  last_active: string | null;
  creation: string;
}

// ---------------------------------------------------------------------------
// Course
// ---------------------------------------------------------------------------
export interface Course {
  name: string;
  title: string;
  description: string;
  short_introduction: string;
  // Optional Amharic translations (empty → students see English)
  title_am?: string | null;
  short_introduction_am?: string | null;
  description_am?: string | null;
  learning_outcomes_am?: string | null;
  image: string | null;
  course_price: number;
  currency: string;
  published: number;
  upcoming: number;
  instructor: string;
  instructor_name: string;
  instructor_image: string | null;
  category: string;
  tags: string;
  avg_rating: number;
  review_count: number;
  enrollment_count: number;
  lesson_count: number;
  video_count: number;
  total_duration: number;
  access_duration_days: number;
  creation: string;
  modified: string;
}

export interface CourseBundle {
  name: string;
  title: string;
  description: string;
  image: string | null;
  price: number;
  currency: string;
  discount_percentage: number;
  original_price: number | null;
  published: number;
  course_count: number;
  courses: { name: string; title: string; image: string | null; published?: number }[];
}

// ---------------------------------------------------------------------------
// Chapter & Lesson
// ---------------------------------------------------------------------------
export interface Chapter {
  name: string;
  title: string;
  title_am?: string | null;
  description: string;
  course: string;
  chapter_number: number;
  lessons: Lesson[];
}

export interface Lesson {
  name: string;
  title: string;
  content: string;
  title_am?: string | null;
  content_am?: string | null;
  chapter: string;
  course?: string;
  lesson_number: number;
  youtube: string | null;
  quiz_id: string | null;
  duration: number;
}

// ---------------------------------------------------------------------------
// Quiz
// ---------------------------------------------------------------------------
export interface Quiz {
  name: string;
  title: string;
  title_am?: string | null;
  course: string;
  lesson?: string;
  max_attempts: number;
  passing_percentage: number;
  // Real LMS Quiz schema field names on this fork:
  enable_negative_marking: number;
  duration: number | string; // Data field — minutes, stored as string
  questions: QuizQuestion[];
  creation: string;
  modified: string;
}

export interface QuizQuestion {
  name: string;
  question: string;
  question_am?: string | null;
  question_type: 'Single Choice' | 'Multiple Choice';
  options: QuizOption[];
  marks: number;
  negative_marks: number;
}

export interface QuizOption {
  option: string;
  option_am?: string | null;
  is_correct?: boolean;
}

// ---------------------------------------------------------------------------
// Certificate
// ---------------------------------------------------------------------------
export interface Certificate {
  name: string;
  student: string;
  student_name: string;
  course: string;
  course_title: string;
  certificate_id: string;
  issue_date: string;
  creation: string;
}

// ---------------------------------------------------------------------------
// Enrollment
// ---------------------------------------------------------------------------
export interface Enrollment {
  name: string;
  member: string;
  member_name: string;
  course: string;
  course_title: string;
  enrollment_date: string;
  progress: number;
  access_start: string | null;
  access_end: string | null;
  is_active: 0 | 1 | null;
  status: 'Active' | 'Completed' | 'Expired' | 'Suspended';
  creation: string;
}

// ---------------------------------------------------------------------------
// Payment
// ---------------------------------------------------------------------------
export interface PaymentTransaction {
  name: string;
  transaction_id: string;
  user: string;
  user_name: string;
  course: string;
  course_title: string;
  original_amount: number;
  currency: string;
  discount_percent: number;
  discount_amount: number;
  final_amount: number;
  payment_method: string;
  status: 'Pending' | 'Processing' | 'Completed' | 'Failed' | 'Pending Verification';
  expires_at: string;
  completed_at: string | null;
  error_message: string | null;
  creation: string;
}

export interface DailyRevenue {
  date: string;
  currency: string;
  transaction_count: number;
  total_amount: number;
}

export interface RevenueBreakdown {
  currency: string;
  transaction_count: number;
  total_amount: number;
}

export interface RevenueStats {
  total_revenue_etb: number;
  total_revenue_usd: number;
  transaction_counts: Record<string, number>;
  daily_revenue: DailyRevenue[];
  // admin_get_revenue_stats has always returned these; nothing typed or
  // rendered them until the acquisition dashboard needed the breakdowns.
  revenue_by_method?: (RevenueBreakdown & { payment_method: string })[];
  revenue_by_course?: (RevenueBreakdown & { course: string; course_title: string })[];
  active_access_count?: number;
  pending_verifications?: number;
}

// ---------------------------------------------------------------------------
// Marketing-site analytics (lms.lms.site_analytics.admin_get_site_analytics)
// ---------------------------------------------------------------------------
export interface TrafficDay {
  date: string;
  visitors: number;
  sessions: number;
  page_views: number;
}

export interface SiteFunnel {
  visitors: number;
  cta_visitors: number;
  signups: number;
  verified_signups: number;
  checkouts_started: number;
  checkouts_paid: number;
  cta_rate: number;
  verified_rate: number;
  paid_rate: number;
}

export interface AbandonedCheckout {
  transaction_id: string;
  user: string;
  course: string;
  course_title: string;
  amount: number;
  currency: string;
  payment_method: string;
  status: string;
  creation: string;
}

export interface SiteAnalytics {
  from_date: string;
  to_date: string;
  /** False until site_analytics.setup() has been run on this environment. */
  collector_ready: boolean;
  traffic: TrafficDay[];
  sources: { source: string; visitors: number }[];
  devices: { device: string; visitors: number }[];
  cta_clicks: { label: string; clicks: number; visitors: number }[];
  scroll_reach: { bucket: string; sessions: number }[];
  contact_submits: number;
  funnel: SiteFunnel;
  abandoned: AbandonedCheckout[];
  abandoned_count: number;
  abandoned_value: number;
  failed_count: number;
  checkout_transactions: number;
  paid_transactions: number;
}

// ---------------------------------------------------------------------------
// Course Access
// ---------------------------------------------------------------------------
export interface CourseAccess {
  name: string;
  user: string;
  course: string;
  access_start: string;
  access_end: string;
  days_remaining: number;
  is_active: boolean;
}

// ---------------------------------------------------------------------------
// Review
// ---------------------------------------------------------------------------
export interface Review {
  name: string;
  owner: string;
  owner_name: string;
  owner_image: string | null;
  course: string;
  course_title: string;
  rating: number;
  review: string;
  creation: string;
}

// ---------------------------------------------------------------------------
// Category
// ---------------------------------------------------------------------------
export interface Category {
  name: string;
  category: string;
  category_am?: string | null;
  title?: string;
  description: string | null;
  image: string | null;
  course_count: number;
  creation: string;
}

// ---------------------------------------------------------------------------
// LMS Settings
// ---------------------------------------------------------------------------
export interface LMSSettings {
  site_name: string;
  logo: string | null;
  favicon: string | null;
  banner_image: string | null;
  description: string;
  default_currency: string;
  payment_methods: string[];
  access_duration_days: number;
  allow_self_enrollment: boolean;
  enable_reviews: boolean;
  enable_certificates: boolean;
}

// ---------------------------------------------------------------------------
// Dashboard Stats
// ---------------------------------------------------------------------------
export interface DashboardStats {
  total_users: number;
  total_courses: number;
  total_enrollments: number;
  total_revenue: number;
  active_users_today: number;
  new_enrollments_today: number;
  revenue_this_month: number;
  completion_rate: number;
  recent_enrollments: Enrollment[];
  recent_payments: PaymentTransaction[];
  revenue_trend: { date: string; amount: number }[];
  enrollment_trend: { date: string; count: number }[];
}

// ---------------------------------------------------------------------------
// Video
// ---------------------------------------------------------------------------
export interface VideoInfo {
  name: string;
  title: string;
  vimeo_id: string;
  vimeo_hash: string;
  duration: number;
  thumbnail: string | null;
  status: 'uploading' | 'processing' | 'available' | 'error';
  size: number;
  lesson: string | null;
  course: string | null;
  creation: string;
}

// ---------------------------------------------------------------------------
// Analytics
// ---------------------------------------------------------------------------
export interface AnalyticsData {
  period: string;
  unique_students: number;
  total_enrollments: number;
  average_progress: number;
  course_completions: number;
  top_courses: { course: string; title: string; enrollments: number }[];
  completion_by_course: { course: string; title: string; completion_rate: number }[];
  enrollment_activity: { date: string; new_enrollments: number }[];
}

// ---------------------------------------------------------------------------
// Generic API types
// ---------------------------------------------------------------------------
export interface PaginatedResponse<T> {
  data: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiResponse<T = unknown> {
  message: T;
}
