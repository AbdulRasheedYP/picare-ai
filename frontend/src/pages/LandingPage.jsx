import { Link } from 'react-router-dom';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';

export default function LandingPage() {
  const { user } = useAuth();

  return (
    <section className="space-y-8">
      <div className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-10 shadow-sm space-y-5">
        <span className="inline-block rounded-full bg-brand-50 text-brand-700 text-xs font-semibold px-3 py-1">
          Pi Ecosystem Issue Intelligence
        </span>
        <h1 className="text-2xl sm:text-4xl font-bold tracking-tight text-slate-900">
          Turn user bug reports into structured developer intelligence.
        </h1>
        <p className="text-slate-600 max-w-2xl text-sm sm:text-base">
          PiCare AI helps Pi application developers and businesses collect customer issues via a
          dedicated Reporting Portal, group duplicates automatically, and investigate root causes
          with AI assistance.
        </p>

        {user ? (
          <div className="flex flex-wrap gap-3 pt-1">
            <Link
              to="/onboarding"
              className="inline-flex items-center min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700"
            >
              Open Developer Onboarding
            </Link>
            <Link
              to="/my-reports"
              className="inline-flex items-center min-h-[44px] px-5 rounded-lg border border-slate-300 text-slate-700 text-sm font-semibold hover:bg-slate-50"
            >
              My Submitted Reports
            </Link>
          </div>
        ) : (
          <PiSignInButton />
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Simple Reporting Portal</h2>
          <p className="mt-1 text-sm text-slate-600">
            Share one link in your Pi app so Pioneers can report bugs with screenshots in seconds.
          </p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Duplicate Grouping</h2>
          <p className="mt-1 text-sm text-slate-600">
            Semantic similarity groups recurring complaints into shared incidents automatically.
          </p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Actionable Investigation</h2>
          <p className="mt-1 text-sm text-slate-600">
            Separates confirmed facts from AI hypotheses and generates verification checklists.
          </p>
        </div>
      </div>
    </section>
  );
}
