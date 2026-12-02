import { useState, useEffect, useMemo, useCallback } from 'react';
import { useContentLang } from '@/lib/contentLanguage';
import { hasAmharic, loc } from '@/lib/localize';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { getCourses, getCategories, getPublicBundles } from '@/api/client';
import { useWishlist } from '@/hooks/useWishlist';
import type { Course, CourseBundle } from '@/types';
import {
  getCourseImageUrl,
  formatPrice,
  formatDuration,
  cn,
} from '@/lib/utils';
import Avatar from '@/components/Avatar';
import HeroBannerCarousel from '@/components/HeroBannerCarousel';
import SPMUTopics from '@/components/SPMUTopics';
import {
  Search,
  Star,
  Clock,
  BookOpen,
  ChevronDown,
  Heart,
  GraduationCap,
  Users,
  Award,
  ShieldCheck,
  ArrowRight,
  Package,
} from 'lucide-react';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const PAGE_SIZE = 12;

// These values map to keys in the backend's `allowed_orders` dict
// (lms.lms.api.get_courses). Mismatched keys silently fall back to
// "creation desc", so keep this in sync with that mapping.
const SORT_OPTIONS = [
  { value: 'creation', labelKey: 'pages:courses.sort_newest' },
  { value: 'enrollment_count', labelKey: 'pages:courses.sort_popular' },
  { value: 'course_price', labelKey: 'pages:courses.sort_price_low' },
  { value: 'course_price_desc', labelKey: 'pages:courses.sort_price_high' },
  { value: 'avg_rating', labelKey: 'pages:courses.sort_rating' },
] as const;

// ---------------------------------------------------------------------------
// Skeleton Card
// ---------------------------------------------------------------------------

function SkeletonCard() {
  return (
    <div className="bg-white rounded-xl overflow-hidden shadow-sm animate-pulse">
      <div className="aspect-video bg-gray-200" />
      <div className="p-4 space-y-3">
        <div className="h-3 bg-gray-200 rounded w-1/4" />
        <div className="h-5 bg-gray-200 rounded w-full" />
        <div className="h-5 bg-gray-200 rounded w-3/4" />
        <div className="flex items-center gap-2">
          <div className="w-6 h-6 rounded-full bg-gray-200" />
          <div className="h-3 bg-gray-200 rounded w-1/3" />
        </div>
        <div className="flex items-center gap-1">
          <div className="h-3 bg-gray-200 rounded w-20" />
        </div>
        <div className="flex items-center justify-between pt-2 border-t border-gray-100">
          <div className="h-3 bg-gray-200 rounded w-16" />
          <div className="h-3 bg-gray-200 rounded w-16" />
          <div className="h-5 bg-gray-200 rounded w-20" />
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Course Card
// ---------------------------------------------------------------------------

interface CourseCardProps {
  course: Course;
}

function BundleCard({ bundle }: { bundle: CourseBundle }) {
  return <Link to={`/bundle/${bundle.name}`} className="group bg-dark rounded-xl overflow-hidden shadow-sm hover:shadow-lg transition-all hover:-translate-y-1 flex flex-col text-white">
    <div className="relative aspect-video overflow-hidden bg-primary/20">{bundle.image ? <img src={bundle.image} alt="" className="w-full h-full object-cover opacity-85 group-hover:scale-105 transition-transform" /> : <Package className="absolute inset-0 m-auto w-12 h-12 text-primary" />}<span className="absolute top-3 left-3 bg-primary text-dark text-xs font-bold px-2.5 py-1 rounded-full">Bundle · {bundle.course_count} courses</span></div>
    <div className="p-4 flex-1 flex flex-col"><h3 className="font-heading font-semibold text-base">{bundle.title}</h3><p className="text-sm text-white/70 line-clamp-2 mt-1">{bundle.description}</p><div className="flex-1" /><div className="pt-3 mt-3 border-t border-white/15 flex items-baseline gap-2"><span className="font-heading font-bold text-primary">{formatPrice(bundle.price, bundle.currency)}</span>{bundle.original_price && <span className="text-xs text-white/50 line-through">{formatPrice(bundle.original_price, bundle.currency)}</span>}</div></div>
  </Link>;
}

function CourseCard({ course }: CourseCardProps) {
  const { t } = useTranslation(['common', 'pages']);
  const { toggleWishlist, isInWishlist } = useWishlist();
  const wishlisted = isInWishlist(course.name);
  const lang = useContentLang();
  const title = loc(course, 'title', lang);

  return (
    <Link
      to={`/course/${course.name}`}
      className="group bg-white rounded-xl overflow-hidden shadow-sm hover:shadow-lg transition-all duration-300 hover:-translate-y-1 flex flex-col"
    >
      {/* Image */}
      <div className="relative aspect-video overflow-hidden">
        <img
          src={getCourseImageUrl(course)}
          alt={title}
          className="w-full h-full object-cover transition-transform duration-300 group-hover:scale-105"
          loading="lazy"
        />
        {/* Category badge */}
        {course.category && (
          <span className="absolute top-3 left-3 bg-dark/90 text-white text-xs font-medium px-2.5 py-1 rounded-full backdrop-blur-sm">
            {loc(course, 'category', lang)}
          </span>
        )}
        {/* Wishlist heart */}
        <button
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
            toggleWishlist(course.name);
          }}
          className={cn(
            'absolute top-3 right-3 w-8 h-8 rounded-full flex items-center justify-center transition-colors',
            wishlisted
              ? 'bg-red-500 text-white'
              : 'bg-white/80 text-gray-600 hover:bg-white hover:text-red-500'
          )}
          aria-label={wishlisted ? t('buttons.remove_from_wishlist') : t('buttons.add_to_wishlist')}
        >
          <Heart className="w-4 h-4" fill={wishlisted ? 'currentColor' : 'none'} />
        </button>
        {/* Coming soon badge */}
        {course.upcoming === 1 && (
          <span className="absolute bottom-3 left-3 bg-dark/90 text-white text-xs font-semibold px-2.5 py-1 rounded-full backdrop-blur-sm">
            {t('pages:courses.coming_soon')}
          </span>
        )}
        {/* Promo badge */}
        {course.upcoming !== 1 &&
          !!course.discount_percent &&
          course.discount_percent > 0 && (
            <span className="absolute bottom-3 left-3 bg-primary text-dark text-xs font-bold px-2.5 py-1 rounded-full shadow-sm">
              {t('pages:courses.discount', { percent: course.discount_percent })}
            </span>
          )}
      </div>

      {/* Content */}
      <div className="p-4 flex flex-col flex-1">
        <h3 className="font-heading font-semibold text-dark text-base line-clamp-2 mb-2">
          {title}
        </h3>
        {hasAmharic(course) && (
          <span
            className="self-start -mt-1 mb-2 inline-flex items-center gap-1 rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-primary-dark"
            title={t('common:content_language.available_in_amharic')}
          >
            EN · <span className="font-ethiopic">አማ</span>
          </span>
        )}

        {/* Instructor */}
        <div className="flex items-center gap-2 mb-2">
          <Avatar
            src={course.instructor_image}
            name={course.instructor_name}
            size={32}
            alt={course.instructor_name}
            className="w-6 h-6 rounded-full object-cover"
          />
          <span className="text-sm text-gray-500 truncate">
            {course.instructor_name}
          </span>
        </div>

        {/* Rating */}
        <div className="flex items-center gap-1 mb-3">
          <Star className="w-4 h-4 text-yellow-400 fill-yellow-400" />
          <span className="text-sm font-medium text-dark">
            {course.avg_rating > 0 ? course.avg_rating.toFixed(1) : t('pages:courses.new')}
          </span>
          {course.review_count > 0 && (
            <span className="text-sm text-gray-400">
              ({course.review_count})
            </span>
          )}
        </div>

        {/* Spacer to push bottom row down */}
        <div className="flex-1" />

        {/* Bottom row */}
        <div className="flex items-center justify-between pt-3 border-t border-gray-100">
          <div className="flex items-center gap-3 text-gray-400 text-xs">
            <span className="flex items-center gap-1">
              <BookOpen className="w-3.5 h-3.5" />
              {course.lesson_count}
            </span>
            <span className="flex items-center gap-1">
              <Clock className="w-3.5 h-3.5" />
              {formatDuration(course.total_duration)}
            </span>
          </div>
          {course.upcoming === 1 ? (
            <span className="font-heading font-bold text-primary text-sm">
              {t('pages:courses.coming_soon')}
            </span>
          ) : !!course.discount_percent && course.discount_percent > 0 ? (
            <span className="flex items-baseline gap-1.5">
              <span className="font-heading font-bold text-primary text-sm">
                {formatPrice(course.course_price, course.currency)}
              </span>
              <span className="text-gray-400 line-through text-xs">
                {formatPrice(course.original_price ?? course.course_price, course.currency)}
              </span>
            </span>
          ) : (
            <span className="font-heading font-bold text-primary text-sm">
              {course.course_price > 0
                ? formatPrice(course.course_price, course.currency)
                : t('course.free')}
            </span>
          )}
        </div>
      </div>
    </Link>
  );
}

// ---------------------------------------------------------------------------
// Main Page
// ---------------------------------------------------------------------------

export default function Courses() {
  const { t } = useTranslation(['common', 'pages']);

  // Filters
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [category, setCategory] = useState('');
  const [orderBy, setOrderBy] = useState('creation');
  const [page, setPage] = useState(1);

  // Debounce search input (300ms)
  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search);
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  // Reset page when filters change
  useEffect(() => {
    setPage(1);
  }, [category, orderBy]);

  const filters = useMemo(
    () => ({
      search: debouncedSearch || undefined,
      category: category || undefined,
      order_by: orderBy,
      limit: PAGE_SIZE,
      offset: (page - 1) * PAGE_SIZE,
    }),
    [debouncedSearch, category, orderBy, page]
  );

  // Fetch courses
  const {
    data: coursesData,
    isLoading: coursesLoading,
    isError: coursesError,
    refetch: refetchCourses,
  } = useQuery({
    queryKey: ['courses', filters],
    queryFn: () => getCourses(filters),
  });

  // Fetch categories
  const { data: categoriesData } = useQuery({
    queryKey: ['categories'],
    queryFn: () => getCategories(),
    staleTime: 10 * 60 * 1000,
  });
  const { data: bundlesData } = useQuery({ queryKey: ['public-bundles'], queryFn: getPublicBundles, staleTime: 5 * 60 * 1000 });
  const bundles = (bundlesData || []) as CourseBundle[];

  // Parse response - handle both paginated and array responses
  const courses: Course[] = useMemo(() => {
    if (!coursesData) return [];
    if (Array.isArray(coursesData)) return coursesData as Course[];
    const d = coursesData as Record<string, unknown>;
    if (typeof d === 'object') {
      if ('courses' in d) return d.courses as Course[];
      if ('data' in d) return d.data as Course[];
    }
    return [];
  }, [coursesData]);

  const totalCourses: number = useMemo(() => {
    if (!coursesData) return 0;
    if (Array.isArray(coursesData)) return coursesData.length;
    if (typeof coursesData === 'object' && 'total' in (coursesData as Record<string, unknown>)) {
      return (coursesData as { total: number }).total;
    }
    return courses.length;
  }, [coursesData, courses.length]);

  const totalPages = Math.max(1, Math.ceil(totalCourses / PAGE_SIZE));

  const contentLang = useContentLang();
  // Option value stays the category docname (the filter key); only the label
  // follows the language of instruction.
  const categories: { value: string; label: string }[] = useMemo(() => {
    if (!categoriesData) return [];
    if (Array.isArray(categoriesData)) {
      return categoriesData.map((c: unknown) =>
        typeof c === 'string'
          ? { value: c, label: c }
          : {
              value: (c as { name: string }).name,
              label: loc({ ...(c as object), category: (c as { category?: string; name: string }).category || (c as { name: string }).name }, 'category', contentLang),
            }
      );
    }
    return [];
  }, [categoriesData, contentLang]);

  const handlePageChange = useCallback((newPage: number) => {
    setPage(newPage);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  return (
    <div className="min-h-screen bg-alabaster">
      {/* Hero rotator — featured course banners.
          Falls back to a static hero block when the catalog is empty
          (won't render anything for an empty courses array). */}
      {courses.length > 0 ? (
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-6">
          <HeroBannerCarousel courses={courses} />
        </div>
      ) : (
        <div
          className="relative bg-dark text-white py-16 sm:py-20 overflow-hidden"
          style={{
            backgroundImage:
              "linear-gradient(rgba(26,47,35,0.78), rgba(26,47,35,0.88)), url('/images/hero.jpg')",
            backgroundSize: 'cover',
            backgroundPosition: 'center',
          }}
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <h1 className="font-heading text-3xl sm:text-4xl lg:text-5xl font-bold mb-3">
              {t('pages:courses.title')}
            </h1>
            <p className="text-primary-light text-lg max-w-2xl">
              {t('pages:courses.subtitle')}
            </p>
          </div>
        </div>
      )}

      {/* Trust strip — academy credentials at a glance */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-8">
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 sm:gap-4">
          <div className="bg-white rounded-xl border border-gray-100 p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary-light/60 flex items-center justify-center text-primary-dark shrink-0">
              <GraduationCap className="w-4 h-4" />
            </div>
            <div>
              <p className="text-xs text-dark-light">{t('pages:courses.programs')}</p>
              <p className="text-base font-semibold text-dark">
                {t('pages:courses.certificates_count', { count: 4 })}
              </p>
            </div>
          </div>
          <div className="bg-white rounded-xl border border-gray-100 p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary-light/60 flex items-center justify-center text-primary-dark shrink-0">
              <BookOpen className="w-4 h-4" />
            </div>
            <div>
              <p className="text-xs text-dark-light">{t('course.curriculum')}</p>
              <p className="text-base font-semibold text-dark">{t('pages:courses.video_theory')}</p>
            </div>
          </div>
          <div className="bg-white rounded-xl border border-gray-100 p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary-light/60 flex items-center justify-center text-primary-dark shrink-0">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <p className="text-xs text-dark-light">{t('pages:courses.certified')}</p>
              <p className="text-base font-semibold text-dark">{t('pages:courses.on_completion')}</p>
            </div>
          </div>
          <div className="bg-white rounded-xl border border-gray-100 p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary-light/60 flex items-center justify-center text-primary-dark shrink-0">
              <Users className="w-4 h-4" />
            </div>
            <div>
              <p className="text-xs text-dark-light">{t('pages:courses.blended')}</p>
              <p className="text-base font-semibold text-dark">{t('pages:courses.online_studio')}</p>
            </div>
          </div>
        </div>
      </div>

      <div id="courses-grid" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {bundles.length > 0 && (
          <section className="mb-10"><div className="flex items-end justify-between mb-4"><div><p className="text-primary text-xs tracking-widest uppercase font-semibold">Save with a bundle</p><h2 className="font-heading text-2xl font-bold text-dark mt-1">Complete your learning path</h2></div></div><div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">{bundles.map(bundle => <BundleCard key={bundle.name} bundle={bundle} />)}</div></section>
        )}
        {/* Search & Filters */}
        <div className="flex flex-col sm:flex-row gap-4 mb-8">
          {/* Search */}
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={t('pages:courses.search_placeholder')}
              className="w-full pl-10 pr-4 py-3 bg-white border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-colors"
            />
          </div>

          {/* Category filter */}
          <div className="relative">
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="appearance-none w-full sm:w-48 px-4 py-3 pr-10 bg-white border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-colors cursor-pointer"
            >
              <option value="">{t('pages:courses.all_categories')}</option>
              {categories.map((cat) => (
                <option key={cat.value} value={cat.value}>
                  {cat.label}
                </option>
              ))}
            </select>
            <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
          </div>

          {/* Sort */}
          <div className="relative">
            <select
              value={orderBy}
              onChange={(e) => setOrderBy(e.target.value)}
              className="appearance-none w-full sm:w-52 px-4 py-3 pr-10 bg-white border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-colors cursor-pointer"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {t(opt.labelKey)}
                </option>
              ))}
            </select>
            <ChevronDown className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400 pointer-events-none" />
          </div>
        </div>

        {/* Course Grid */}
        {coursesLoading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
            {Array.from({ length: PAGE_SIZE }).map((_, i) => (
              <SkeletonCard key={i} />
            ))}
          </div>
        ) : coursesError ? (
          <div className="text-center py-16">
            <p className="text-gray-500 mb-4">
              {t('errors.generic')}
            </p>
            <button
              onClick={() => refetchCourses()}
              className="px-6 py-2 bg-dark text-white rounded-lg hover:bg-primary/90 transition-colors text-sm font-medium"
            >
              {t('buttons.retry')}
            </button>
          </div>
        ) : courses.length === 0 ? (
          <div className="text-center py-16">
            <BookOpen className="w-12 h-12 text-gray-300 mx-auto mb-4" />
            <h3 className="font-heading text-lg font-semibold text-dark mb-1">
              {t('course.no_courses')}
            </h3>
            <p className="text-gray-500 text-sm">
              {debouncedSearch || category
                ? t('pages:courses.adjust_filters')
                : t('pages:courses.check_back')}
            </p>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-6">
              {courses.map((course) => (
                <CourseCard key={course.name} course={course} />
              ))}
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex items-center justify-center gap-2 mt-10">
                <button
                  onClick={() => handlePageChange(page - 1)}
                  disabled={page === 1}
                  className="px-3 py-2 text-sm rounded-lg border border-gray-200 bg-white hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  {t('buttons.previous')}
                </button>

                {Array.from({ length: totalPages }).map((_, i) => {
                  const pageNum = i + 1;
                  // Show first, last, current, and neighbors
                  if (
                    pageNum === 1 ||
                    pageNum === totalPages ||
                    Math.abs(pageNum - page) <= 1
                  ) {
                    return (
                      <button
                        key={pageNum}
                        onClick={() => handlePageChange(pageNum)}
                        className={cn(
                          'w-10 h-10 text-sm rounded-lg border transition-colors',
                          pageNum === page
                            ? 'bg-dark text-white border-primary'
                            : 'bg-white border-gray-200 hover:bg-gray-50 text-dark'
                        )}
                      >
                        {pageNum}
                      </button>
                    );
                  }
                  // Show ellipsis
                  if (
                    (pageNum === 2 && page > 3) ||
                    (pageNum === totalPages - 1 && page < totalPages - 2)
                  ) {
                    return (
                      <span key={pageNum} className="px-1 text-gray-400">
                        ...
                      </span>
                    );
                  }
                  return null;
                })}

                <button
                  onClick={() => handlePageChange(page + 1)}
                  disabled={page === totalPages}
                  className="px-3 py-2 text-sm rounded-lg border border-gray-200 bg-white hover:bg-gray-50 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
                >
                  {t('buttons.next')}
                </button>
              </div>
            )}
          </>
        )}
      </div>

      {/* SPMU Skill Topics */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <SPMUTopics />
      </div>

      {/* Meet Your Instructor — anchored to Eden Kassahun, the academy
          founder & lead educator. Static for now; later pull from a
          real instructor profile when we expose one. */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="bg-white rounded-2xl border border-gray-100 overflow-hidden grid grid-cols-1 md:grid-cols-[280px_1fr]">
          <div className="aspect-square md:aspect-auto md:min-h-[260px] bg-primary/15">
            <img
              src="/images/eden-kassahun.jpg"
              alt={t('pages:courses.instructor_image_alt')}
              className="w-full h-full object-cover object-top"
            />
          </div>
          <div className="p-6 sm:p-8 flex flex-col justify-center">
            <div className="flex items-center gap-2 text-primary-dark text-xs uppercase tracking-[0.2em] font-medium mb-2">
              <Award className="w-3.5 h-3.5" />
              <span>{t('pages:courses.meet_instructor')}</span>
            </div>
            <h2 className="font-heading text-2xl sm:text-3xl font-bold text-dark mb-2">
              Eden Kassahun
            </h2>
            <p className="text-sm text-dark-light mb-4">
              {t('pages:courses.instructor_role')}
            </p>
            <p className="text-sm text-dark-light leading-relaxed">
              {t('pages:courses.instructor_bio')}
            </p>
          </div>
        </div>
      </div>

      {/* Final CTA banner */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-12">
        <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-dark to-dark-light p-8 sm:p-10">
          <div className="absolute -top-12 -right-12 w-48 h-48 rounded-full bg-primary/10" />
          <div className="absolute -bottom-10 -left-10 w-36 h-36 rounded-full bg-primary/5" />
          <div className="relative z-10 grid grid-cols-1 md:grid-cols-[1fr_auto] gap-6 items-center">
            <div>
              <h2 className="font-heading text-2xl sm:text-3xl font-bold text-white mb-2">
                {t('pages:courses.cta_title')}
              </h2>
              <p className="text-primary-light text-base max-w-xl">
                {t('pages:courses.cta_description')}
              </p>
            </div>
            <Link
              to="#courses-grid"
              onClick={(e) => {
                e.preventDefault();
                document.getElementById('courses-grid')?.scrollIntoView({ behavior: 'smooth' });
              }}
              className="inline-flex items-center gap-2 bg-primary hover:bg-primary-dark text-dark font-semibold px-6 py-3 rounded-lg transition-colors whitespace-nowrap"
            >
              {t('pages:courses.browse_programs')} <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
