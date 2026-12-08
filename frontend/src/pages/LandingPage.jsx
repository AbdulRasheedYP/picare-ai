import { Link } from 'react-router-dom';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Register & Generate Link',
    desc: 'Set up your organization in a 3-step guided wizard and get a custom Reporting Portal URL.',
  },
  {
    step: '02',
    title: 'Collect Structured Reports',
    desc: 'Pioneers submit clear bug descriptions and sanitized screenshots right inside Pi Browser.',
  },
  {
    step: '03',
    title: 'AI Triage & Resolution',
    desc: 'Gemini redacts secrets, groups duplicate complaints via pgvector, and drafts verification plans.',
  },
];

export default function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-3xl border border-slate-200/80 bg-white p-6 sm:p-10 lg:p-12 shadow-elevated">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 border border-brand-100 px-3.5 py-1 text-xs font-semibold text-brand-700">
            <span className="h-2 w-2 rounded-full bg-brand-600" />
            Pi Ecosystem Issue Intelligence
          </span>

          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight text-slate-900 leading-tight">
            Turn user bug reports into structured developer intelligence.
          </h1>

          <p className="text-slate-600 max-w-2xl text-sm sm:text-base leading-relaxed">
            PiCare AI gives every Pi application a zero-friction Reporting Portal, automatic
            semantic duplicate grouping, and verified AI root-cause triage—while keeping Pioneers
            updated end to end.
          </p>

          {user ? (
            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Link to="/onboarding" className="ui-btn-primary">
                <span>Open Developer Onboarding</span>
                <span aria-hidden="true">→</span>
              </Link>
              <Link to="/directory" className="ui-btn-secondary">
                Explore Pi Apps Directory
              </Link>
              <Link to="/my-reports" className="ui-btn-secondary">
                My Submitted Reports
              </Link>
            </div>
          ) : (
            <div className="pt-2 space-y-3">
              <PiSignInButton />
              <div>
                <Link
                  to="/directory"
                  className="inline-flex items-center text-xs font-semibold text-brand-600 hover:underline"
                >
                  Browse Public Pi App Reliability Directory →
                </Link>
              </div>
            </div>
          )}
        </div>
      </section>

      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold text-slate-900">How PiCare AI Works</h2>
            <p className="text-xs text-slate-500">
              End-to-end reliability loop for Pi developers and Pioneers
            </p>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div key={item.step} className="ui-card p-6 space-y-3">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-brand-50 text-xs font-bold text-brand-700">
                {item.step}
              </span>
              <h3 className="font-semibold text-slate-900">{item.title}</h3>
              <p className="text-sm text-slate-600 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Simple Reporting Portal</h3>
          <p className="text-sm text-slate-600">
            Share one link in your Pi app so Pioneers can report bugs with screenshots in seconds.
          </p>
        </div>
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Duplicate Grouping</h3>
          <p className="text-sm text-slate-600">
            Semantic similarity groups recurring complaints into shared incidents automatically.
          </p>
        </div>
        <div className="ui-card p-5 space-y-1.5">
          <h3 className="font-semibold text-slate-900">Actionable Investigation</h3>
          <p className="text-sm text-slate-600">
            Separates confirmed facts from AI hypotheses and generates verification checklists.
          </p>
        </div>
      </section>
    </div>
  );
}
