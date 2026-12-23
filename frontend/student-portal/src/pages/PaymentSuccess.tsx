import { useMemo, useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { checkPaymentStatus, getCourseDetail } from '@/api/client';
import type { Course, PaymentTransaction } from '@/types';
import {
  formatPrice,
  getPaymentMethodLabel,
  formatDate,
  cn,
} from '@/lib/utils';
import { CheckCircle, BookOpen, Clock, LayoutDashboard, Loader2, XCircle } from 'lucide-react';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

const BUNDLE_ID = 'all-courses-bundle';
const BUNDLE_PREFIX = 'bundle:';
const POLL_INTERVAL_MS = 4_000;
const POLL_WINDOW_MS = 60_000;

type PaymentState = 'confirming' | 'completed' | 'failed' | 'unconfirmed';

// ---------------------------------------------------------------------------
// Main Page
// ---------------------------------------------------------------------------

export default function PaymentSuccess() {
  const { search } = useLocation();
  const queryClient = useQueryClient();

  // Chapa HTML-escapes the return URL, so its separators arrive as "&amp;".
  const searchParams = useMemo(
    () => new URLSearchParams(search.replace(/&amp;/g, '&')),
    [search]
  );

  const courseId = searchParams.get('course') || '';
  const transactionId = searchParams.get('transaction') || '';
  const isBundle = courseId === BUNDLE_ID || courseId.startsWith(BUNDLE_PREFIX);

  // Entrance animation state
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    // Trigger the entrance animation after mount
    const timer = setTimeout(() => setVisible(true), 50);
    return () => clearTimeout(timer);
  }, []);

  // ---------------------------------------------------------------------------
  // Data fetching
  // ---------------------------------------------------------------------------

  // Being sent back here does not prove the payment went through, so ask the
  // backend, which checks with the provider and unlocks the course if it did.
  const [timedOut, setTimedOut] = useState(false);

  const { data: transactionData, refetch } = useQuery({
    queryKey: ['paymentStatus', transactionId],
    queryFn: () => checkPaymentStatus(transactionId),
    enabled: !!transactionId,
    staleTime: 0,
    refetchInterval: (query) => {
      const status = (query.state.data as Partial<PaymentTransaction> | undefined)?.status;
      return timedOut || status === 'Completed' || status === 'Failed' ? false : POLL_INTERVAL_MS;
    },
  });

  const { data: courseData } = useQuery({
    queryKey: ['course', courseId],
    queryFn: () => getCourseDetail(courseId),
    enabled: !!courseId && !isBundle,
  });

  const transaction = transactionData as Partial<PaymentTransaction> | undefined;
  const course = courseData as Course | undefined;

  let state: PaymentState = 'confirming';
  if (transaction?.status === 'Completed') state = 'completed';
  else if (transaction?.status === 'Failed') state = 'failed';
  else if (!transactionId || timedOut) state = 'unconfirmed';

  useEffect(() => {
    if (state !== 'confirming') return;
    const timer = setTimeout(() => setTimedOut(true), POLL_WINDOW_MS);
    return () => clearTimeout(timer);
  }, [state]);

  useEffect(() => {
    if (state !== 'completed') return;
    void queryClient.invalidateQueries({ queryKey: ['courseAccess'] });
    void queryClient.invalidateQueries({ queryKey: ['enrolledCourses'] });
  }, [state, queryClient]);

  // ---------------------------------------------------------------------------
  // Derived values
  // ---------------------------------------------------------------------------

  const courseTitle = useMemo(() => {
    if (isBundle) return transaction?.course_title || 'Course Bundle';
    if (transaction?.course_title) return transaction.course_title;
    if (course?.title) return course.title;
    return 'Course';
  }, [isBundle, transaction, course]);

  const amountPaid = useMemo(() => {
    // check_payment_status returns `amount`; fall back to final_amount for safety.
    const amt = transaction?.amount ?? transaction?.final_amount;
    if (amt != null && transaction?.currency) {
      return formatPrice(amt, transaction.currency);
    }
    return null;
  }, [transaction]);

  const paymentMethod = useMemo(() => {
    if (transaction?.payment_method) {
      return getPaymentMethodLabel(transaction.payment_method);
    }
    return null;
  }, [transaction]);

  const completedDate = useMemo(() => {
    if (transaction?.completed_at) return formatDate(transaction.completed_at);
    if (transaction?.creation) return formatDate(transaction.creation);
    return formatDate(new Date().toISOString());
  }, [transaction]);

  const accessEnd = useMemo(() => {
    // 30 days from completion
    const base = transaction?.completed_at || transaction?.creation || new Date().toISOString();
    const end = new Date(base);
    end.setDate(end.getDate() + 30);
    return formatDate(end.toISOString());
  }, [transaction]);

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="min-h-screen bg-alabaster flex items-center justify-center px-4 py-12">
      <div
        className={cn(
          'max-w-lg w-full transition-all duration-500 ease-out',
          visible
            ? 'opacity-100 translate-y-0 scale-100'
            : 'opacity-0 translate-y-4 scale-95'
        )}
      >
        {/* Checkmark animation */}
        <div className="flex justify-center mb-6">
          <div
            className={cn(
              'w-20 h-20 rounded-full flex items-center justify-center transition-transform duration-700 ease-out',
              state === 'completed' ? 'bg-green-100' : state === 'failed' ? 'bg-red-100' : 'bg-amber-100',
              visible ? 'scale-100' : 'scale-0'
            )}
          >
            {state === 'completed' && <CheckCircle className="w-10 h-10 text-green-500" />}
            {state === 'failed' && <XCircle className="w-10 h-10 text-red-500" />}
            {state === 'confirming' && <Loader2 className="w-10 h-10 text-amber-600 animate-spin" />}
            {state === 'unconfirmed' && <Clock className="w-10 h-10 text-amber-600" />}
          </div>
        </div>

        {/* Heading */}
        <h1 className="font-heading text-2xl font-bold text-dark text-center mb-2">
          {state === 'completed' && 'Payment Successful!'}
          {state === 'confirming' && 'Confirming your payment…'}
          {state === 'unconfirmed' && "We haven't confirmed your payment yet"}
          {state === 'failed' && 'Payment not completed'}
        </h1>
        <p role="status" className="text-gray-500 text-center text-sm mb-8">
          {state === 'completed' && (
            <>
              You now have 30-day access to{' '}
              <span className="font-medium text-dark">{courseTitle}</span>
            </>
          )}
          {state === 'confirming' && 'This usually takes a few seconds. Please keep this page open.'}
          {state === 'unconfirmed' &&
            "If you've paid, please don't pay again. Check again in a few minutes, or contact support if your course stays locked."}
          {state === 'failed' && 'Your course has not been unlocked. You can try the payment again.'}
        </p>

        {/* Transaction details card, once confirmed */}
        {state === 'completed' && (
          <div
            className={cn(
              'bg-white rounded-xl border border-gray-100 p-5 mb-6 transition-all duration-500 delay-200 ease-out',
              visible
                ? 'opacity-100 translate-y-0'
                : 'opacity-0 translate-y-4'
            )}
          >
            <div className="space-y-3">
              {/* Transaction ID */}
              {(transactionId || transaction?.transaction_id) && (
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Transaction ID</span>
                  <span className="font-mono text-dark text-xs">
                    {transaction?.transaction_id || transactionId}
                  </span>
                </div>
              )}

              {/* Amount paid */}
              {amountPaid && (
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Amount Paid</span>
                  <span className="font-semibold text-dark">{amountPaid}</span>
                </div>
              )}

              {/* Payment method */}
              {paymentMethod && (
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Payment Method</span>
                  <span className="text-dark">{paymentMethod}</span>
                </div>
              )}

              {/* Date */}
              <div className="flex items-center justify-between text-sm">
                <span className="text-gray-500">Date</span>
                <span className="text-dark">{completedDate}</span>
              </div>

              {/* Access period */}
              <div className="border-t border-gray-100 pt-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Access Period</span>
                  <span className="text-dark">
                    {completedDate} &rarr; {accessEnd}
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* CTA Buttons */}
        <div
          className={cn(
            'flex flex-col sm:flex-row items-center gap-3 transition-all duration-500 delay-300 ease-out',
            visible
              ? 'opacity-100 translate-y-0'
              : 'opacity-0 translate-y-4'
          )}
        >
          {state === 'failed' && courseId ? (
            <Link
              to={`/payment/${courseId}`}
              className="w-full sm:flex-1 py-3 bg-dark text-white rounded-lg text-sm font-medium text-center hover:bg-primary/90 transition-colors"
            >
              Try Again
            </Link>
          ) : state === 'unconfirmed' && transactionId ? (
            <button
              type="button"
              onClick={() => {
                setTimedOut(false);
                void refetch();
              }}
              className="w-full sm:flex-1 py-3 bg-dark text-white rounded-lg text-sm font-medium text-center hover:bg-primary/90 transition-colors"
            >
              Check Again
            </button>
          ) : state !== 'completed' ? null : isBundle ? (
            <Link
              to="/my-courses"
              className="w-full sm:flex-1 py-3 bg-dark text-white rounded-lg text-sm font-medium text-center hover:bg-primary/90 transition-colors inline-flex items-center justify-center gap-2"
            >
              <BookOpen className="w-4 h-4" />
              Go to My Courses
            </Link>
          ) : (
            <Link
              to={`/learn/${courseId}`}
              className="w-full sm:flex-1 py-3 bg-dark text-white rounded-lg text-sm font-medium text-center hover:bg-primary/90 transition-colors inline-flex items-center justify-center gap-2"
            >
              <BookOpen className="w-4 h-4" />
              Go to Course
            </Link>
          )}

          <Link
            to="/dashboard"
            className="w-full sm:flex-1 py-3 border border-gray-200 text-dark rounded-lg text-sm font-medium text-center hover:bg-gray-50 transition-colors inline-flex items-center justify-center gap-2"
          >
            <LayoutDashboard className="w-4 h-4" />
            Go to Dashboard
          </Link>
        </div>
      </div>
    </div>
  );
}
