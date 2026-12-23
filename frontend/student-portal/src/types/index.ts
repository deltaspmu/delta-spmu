export interface User {
  name: string;
  email: string;
  full_name: string;
  first_name: string;
  last_name: string;
  user_image: string | null;
  bio: string | null;
  roles: string[];
  enabled: number;
  language: string;
  creation?: string;
  /** Confirmed by SMS; used for phone login. */
  verified_phone?: string | null;
  /** Signed up by phone: `email` is a placeholder, so never show it. */
  phone_only?: boolean;
  /** Saved on the Profile page; empty until the student changes one. */
  notification_preferences?: {
    email_notifications?: boolean;
    course_updates?: boolean;
    promotional_emails?: boolean;
  };
}

export interface Course {
  name: string;
  title: string;
  description: string;
  short_introduction: string;
  // Optional Amharic content — pick via lib/localize `loc()`, never directly.
  title_am?: string | null;
  short_introduction_am?: string | null;
  description_am?: string | null;
  learning_outcomes_am?: string | null;
  category_am?: string | null;
  image: string | null;
  course_price: number;
  currency: string;
  // Promotional pricing surfaced by get_courses. course_price is the price
  // actually charged; original_price is a higher compare-at price shown struck
  // through when discount_percent > 0 (final_price === course_price).
  discount_percent?: number;
  final_price?: number;
  original_price?: number;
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
  creation: string;
  modified: string;
}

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
  lesson_number: number;
  youtube: string | null; // Vimeo video ID stored as "id/hash"
  quiz_id: string | null;
  duration: number;
  is_completed?: boolean;
  is_preview?: number; // 1 if the lesson is viewable as a public preview
}

export interface Quiz {
  name: string;
  title: string;
  title_am?: string | null;
  course: string;
  max_attempts: number;
  passing_percentage: number;
  negative_marking: number;
  time_limit: number;
  questions: QuizQuestion[];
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
  option_am?: string | null; // display-only; `option` (English) is the submitted answer
  is_correct?: boolean; // Only available in admin
}

export interface QuizSubmission {
  // `submit_quiz` returns the percentage in `score`. `score_percentage` is kept
  // for backward-compat but is not sent by the current backend.
  score: number;
  score_percentage?: number;
  passed: boolean;
  total_questions: number;
  correct_count: number;
  attempt_number: number;
}

export interface Certificate {
  name: string;
  student: string;
  student_name: string;
  course: string;
  course_title: string;
  certificate_id: string;
  issue_date: string;
}

export interface CourseAccess {
  has_access: boolean;
  access_start: string | null;
  access_end: string | null;
  days_remaining: number;
  is_expiring_soon: boolean;
}

export interface PaymentInfo {
  original_price: number;
  discount_percent: number;
  discount_amount: number;
  final_price: number;
  currency: string;
  bundle_available: boolean;
  bundle_price: number;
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
  courses: Pick<Course, 'name' | 'title' | 'image' | 'short_introduction' | 'course_price' | 'currency'>[];
}

export interface PaymentTransaction {
  name: string;
  transaction_id: string;
  user: string;
  course: string;
  course_title: string;
  original_amount: number;
  // The backend Payment Transaction doctype stores the charged value in
  // `amount`; this is what check_payment_status / get_user_transactions return.
  // (`original_amount` / `final_amount` are legacy columns from the fork.)
  amount: number;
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

export interface CourseProgress {
  progress_percentage: number;
  completed_lessons: string[];
  total_lessons: number;
}

export interface Review {
  name: string;
  owner: string;
  owner_name: string;
  owner_image: string | null;
  course: string;
  rating: number;
  review: string;
  creation: string;
}

export interface Notification {
  name: string;
  subject: string;
  message: string;
  read: boolean;
  creation: string;
  type: string;
}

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

export interface Branding {
  site_name: string;
  logo: string | null;
  favicon: string | null;
  banner_image: string | null;
  description: string;
}
