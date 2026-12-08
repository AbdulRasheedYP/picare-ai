import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getPortalDirectory } from '../api/reportingApi';
import { listOrgApplications, listOrganizations } from '../api/tenancyApi';
import { RadialProgressRing, StackedHealthBar } from '../components/AnalyticsCharts';
import { ErrorBanner, LoadingState } from '../components/EmptyState';
import PiSignInButton from '../components/PiSignInButton';
import { useAuth } from '../context/AuthContext';
import { AppCard } from '../features/onboarding/AppSetupCard';

const PIPELINE_SHOWCASE = [
  {
    id: 'report',
    label: '1. Report',
    badge: 'Pi Browser Portal · 12s',
    title: 'Pioneer submits checkout freeze screenshot',
    lines: [
      'App: PiMart Checkout · Category: payment',
      'Ref: PIC-2026-000142 · User: @pioneer_maya',
      'Image: EXIF GPS metadata stripped & UUID stored',
    ],
    footer: '42 Pioneers clicked "Me Too (+1)" before submitting duplicates',
  },
  {
    id: 'redact',
    label: '2. Redact',
    badge: 'Zero-Trust Privacy Shield',
    title: 'Secrets & wallet passphrases scrubbed pre-AI',
    lines: [
      'Auth Bearer / JWT  ->  [REDACTED_TOKEN]',
      '24-word mnemonic    ->  [REDACTED_PASSPHRASE]',
      'PII Email / Phone   ->  [REDACTED_CONTACT]',
    ],
    footer: '100% redacted locally before Gemini ever sees payload',
  },
  {
    id: 'cluster',
    label: '3. AI Triage',
    badge: 'pgvector 768d + Gemini Multimodal',
    title: 'Auto-clustered (0.91 similarity) with root-cause plan',
    lines: [
      'Confirmed Fact: Step 3 approval fires before callback binds',
      'AI Hypothesis: Timeout handler missing on reconnect flow',
      'Severity Elevated: CRITICAL (payment category guard)',
    ],
    footer: 'Separates Confirmed Facts from Unverified AI Hypotheses',
  },
  {
    id: 'fix',
    label: '4. Ship & Earn',
    badge: 'Verified Fix + Hunter Rank',
    title: 'Developer ships patch · Pioneers verify resolution',
    lines: [
      'Status: Resolved -> Verified by @pioneer_maya',
      'Hunter Score: +12 pts · Badge: Silver Sentinel',
      'Live App Pulse: PiMart Checkout -> Operational',
    ],
    footer: 'Real ecosystem trust loop driving Pioneer engagement',
  },
];

const WORKFLOW_STEPS = [
  {
    step: '01',
    title: 'Register & Generate Link',
    desc: 'Set up your organization in a 4-step guided wizard and get a custom Reporting Portal URL.',
  },
  {
    step: '02',
    title: 'Collect Structured Reports',
    desc: 'Pioneers check live app status, click "Me Too (+1)", or submit screenshots inside Pi Browser.',
  },
  {
    step: '03',
    title: 'AI Triage & Resolution',
    desc: 'Gemini redacts secrets, groups duplicate complaints via pgvector, and drafts verification plans.',
  },
];

const HEALTH_STYLE = {
  operational: {
    label: 'Operational',
    classes: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dot: 'bg-emerald-500',
  },
  degraded: {
    label: 'Investigating',
    classes: 'bg-amber-50 text-amber-800 border-amber-200',
    dot: 'bg-amber-500',
  },
  critical: {
    label: 'Critical Alert',
    classes: 'bg-red-50 text-red-700 border-red-200',
    dot: 'bg-red-500',
  },
};

function AuthenticatedHomeHub({ user }) {
  const [orgs, setOrgs] = useState([]);
  const [selectedOrgId, setSelectedOrgId] = useState('');
  const [apps, setApps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadWorkspace = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const orgList = await listOrganizations();
      setOrgs(orgList);
      if (orgList.length > 0) {
        const firstId = orgList[0].id;
        setSelectedOrgId(firstId);
        const appList = await listOrgApplications(firstId);
        setApps(appList);
      } else {
        setApps([]);
      }
    } catch (err) {
      setError(err.message || 'Unable to load workspace summary.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorkspace();
  }, [loadWorkspace]);

  const handleOrgSwitch = async (orgId) => {
    setSelectedOrgId(orgId);
    try {
      const appList = await listOrgApplications(orgId);
      setApps(appList);
    } catch (err) {
      setError(err.message || 'Unable to load applications.');
    }
  };

  const selectedOrg = orgs.find((o) => o.id === selectedOrgId) || null;
  const activeAppsCount = apps.filter((a) => a.is_active).length;
  const pausedAppsCount = apps.length - activeAppsCount;

  return (
    <div className="space-y-5">
      <section className="ui-card p-5 sm:p-6 bg-gradient-to-br from-white via-white to-brand-50/50 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 border border-brand-100 px-3 py-0.5 text-xs font-semibold text-brand-700">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Signed in as @{user.pi_username}
            </span>
            <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight text-slate-900">
              PiCare AI Workspace Hub
            </h1>
            <p className="text-xs sm:text-sm text-slate-600">
              Launch app dashboards, track bug reports, or explore live Pi app reliability.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link to="/onboarding" className="ui-btn-primary text-xs px-4">
              {orgs.length === 0 ? 'Start 4-Step Setup →' : '+ Setup New App'}
            </Link>
            <Link to="/directory" className="ui-btn-secondary text-xs px-3.5">
              Explore Pi Apps Directory
            </Link>
            <Link to="/my-reports" className="ui-btn-secondary text-xs px-3.5">
              My Submitted Reports
            </Link>
          </div>
        </div>

        {apps.length > 0 && (
          <div className="pt-3 border-t border-slate-200/70 grid gap-4 sm:grid-cols-12 items-center">
            <div className="sm:col-span-5 grid grid-cols-3 gap-2">
              <div className="rounded-xl border border-slate-200/80 bg-white px-3 py-2">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Orgs</p>
                <p className="text-base font-extrabold text-slate-900 tabular-nums">
                  {orgs.length}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-white px-3 py-2">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Apps</p>
                <p className="text-base font-extrabold text-brand-700 tabular-nums">
                  {apps.length}
                </p>
              </div>
              <div className="rounded-xl border border-slate-200/80 bg-white px-3 py-2">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Plan</p>
                <p className="text-base font-extrabold text-emerald-700 uppercase">
                  {selectedOrg?.plan || 'free'}
                </p>
              </div>
            </div>
            <div className="sm:col-span-7 rounded-xl border border-slate-200/80 bg-white px-3.5 py-2.5">
              <StackedHealthBar
                title="Portal Availability in Selected Workspace"
                segments={[
                  {
                    label: 'Active',
                    count: activeAppsCount,
                    colorClass: 'bg-emerald-500',
                    textClass: 'text-emerald-700',
                  },
                  {
                    label: 'Paused',
                    count: pausedAppsCount,
                    colorClass: 'bg-slate-400',
                    textClass: 'text-slate-600',
                  },
                ]}
              />
            </div>
          </div>
        )}
      </section>

      <ErrorBanner message={error} onRetry={loadWorkspace} />

      {loading ? (
        <LoadingState message="Loading your PiCare workspace..." />
      ) : orgs.length === 0 || apps.length === 0 ? (
        <section className="grid gap-4 sm:grid-cols-3">
          <Link
            to="/onboarding"
            className="ui-card p-6 space-y-2 border-brand-200 bg-brand-50/40 hover:shadow-elevated transition"
          >
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-brand-600 text-xs font-bold text-white">
              1
            </span>
            <h2 className="font-bold text-slate-900">Developer 4-Step Setup →</h2>
            <p className="text-sm text-slate-600">
              {orgs.length === 0
                ? 'Create your organization and register your first Pi app in 60 seconds.'
                : `Add your first Pi app inside ${selectedOrg?.name || 'your workspace'}.`}
            </p>
          </Link>

          <Link to="/directory" className="ui-card p-6 space-y-2 hover:shadow-elevated transition">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-100 text-xs font-bold text-emerald-800">
              2
            </span>
            <h2 className="font-bold text-slate-900">Explore Ecosystem Directory →</h2>
            <p className="text-sm text-slate-600">
              Browse live Pi applications, view bug resolution rates, or report an issue.
            </p>
          </Link>

          <Link to="/my-reports" className="ui-card p-6 space-y-2 hover:shadow-elevated transition">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-slate-100 text-xs font-bold text-slate-700">
              3
            </span>
            <h2 className="font-bold text-slate-900">Track My Bug Reports →</h2>
            <p className="text-sm text-slate-600">
              Follow developer status updates and confirm verified fixes in Pi Browser.
            </p>
          </Link>
        </section>
      ) : (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-lg font-bold text-slate-900">Your Applications</h2>
              {selectedOrg?.plan === 'pro' && (
                <span className="rounded-full bg-emerald-100 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold uppercase text-emerald-800">
                  PRO Workspace
                </span>
              )}
            </div>

            {orgs.length > 1 && (
              <select
                aria-label="Switch active organization"
                value={selectedOrgId}
                onChange={(e) => handleOrgSwitch(e.target.value)}
                className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-xs font-semibold leading-snug"
              >
                {orgs.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name} ({org.role})
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            {apps.map((app) => (
              <AppCard key={app.id} app={app} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}

export default function LandingPage() {
  const { user, loading } = useAuth();
  const [activeStage, setActiveStage] = useState(PIPELINE_SHOWCASE[0].id);
  const [directoryPreview, setDirectoryPreview] = useState(null);

  useEffect(() => {
    if (user || loading) {
      return;
    }
    let mounted = true;
    getPortalDirectory()
      .then((data) => {
        if (mounted) {
          setDirectoryPreview(data);
        }
      })
      .catch(() => {
        // Optional live stats preview degrades quietly when offline/mocked
      });
    return () => {
      mounted = false;
    };
  }, [user, loading]);

  if (loading) {
    return <LoadingState message="Checking Pi session..." />;
  }

  if (user) {
    return <AuthenticatedHomeHub user={user} />;
  }

  const currentStage =
    PIPELINE_SHOWCASE.find((item) => item.id === activeStage) || PIPELINE_SHOWCASE[0];
  const liveApps = directoryPreview?.apps?.slice(0, 3) || [];
  const liveSummary = directoryPreview?.summary;

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-3xl border border-slate-200/80 bg-gradient-to-br from-white via-white to-brand-50/60 p-6 sm:p-10 shadow-elevated">
        <div className="grid gap-8 lg:grid-cols-12 items-center">
          <div className="lg:col-span-7 space-y-5">
            <span className="inline-flex items-center gap-2 rounded-full bg-brand-50 border border-brand-100 px-3.5 py-1 text-xs font-semibold text-brand-700">
              <span className="h-2 w-2 rounded-full bg-emerald-500 animate-pulse" />
              Pi Next Ecosystem Trust &amp; AI Triage Layer
            </span>

            <h1 className="text-3xl sm:text-4xl lg:text-[2.6rem] font-extrabold tracking-tight text-slate-900 leading-[1.15]">
              Turn user bug reports into structured developer intelligence.
            </h1>

            <p className="text-slate-600 max-w-2xl text-sm sm:text-base leading-relaxed">
              Pioneers check live Pi app health, confirm active bugs with one tap, and climb Bug
              Hunter ranks—while developers get redacted, deduplicated AI root-cause triage powered
              by Pi Auth &amp; Pi Payments.
            </p>

            <div className="pt-1 flex flex-wrap items-start gap-3">
              <PiSignInButton />
              <Link to="/directory" className="ui-btn-secondary text-sm">
                Live Pi App Status &amp; Directory →
              </Link>
            </div>

            {liveSummary && (
              <div className="grid grid-cols-3 gap-3 pt-2 max-w-lg">
                <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-3.5 py-2.5">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Live Apps</p>
                  <p className="text-lg sm:text-xl font-extrabold text-slate-900 tabular-nums">
                    {liveSummary.active_apps}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-3.5 py-2.5">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Analyzed</p>
                  <p className="text-lg sm:text-xl font-extrabold text-brand-700 tabular-nums">
                    {liveSummary.total_reports}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200/80 bg-white/90 px-3.5 py-2.5">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Fixed</p>
                  <p className="text-lg sm:text-xl font-extrabold text-emerald-700 tabular-nums">
                    {liveSummary.total_resolved_incidents}
                  </p>
                </div>
              </div>
            )}
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-2xl bg-slate-950 text-slate-100 p-5 space-y-4 shadow-xl border border-slate-800">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-[11px] font-mono uppercase tracking-wider text-brand-300">
                  Interactive AI Pipeline
                </span>
                <span className="rounded-full bg-emerald-500/15 border border-emerald-500/30 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                  {currentStage.badge}
                </span>
              </div>

              <div
                className="grid grid-cols-2 xl:grid-cols-4 gap-1.5"
                role="tablist"
                aria-label="Pipeline preview"
              >
                {PIPELINE_SHOWCASE.map((item) => {
                  const selected = item.id === currentStage.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      role="tab"
                      aria-selected={selected}
                      onClick={() => setActiveStage(item.id)}
                      className={`min-h-[36px] rounded-lg px-2 py-1 text-[11px] font-semibold transition ${
                        selected
                          ? 'bg-brand-600 text-white shadow-sm'
                          : 'bg-slate-900 text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                      }`}
                    >
                      {item.label}
                    </button>
                  );
                })}
              </div>

              <div className="rounded-xl bg-slate-900/90 border border-slate-800 p-4 space-y-2.5">
                <p className="text-xs font-bold text-white">{currentStage.title}</p>
                <div className="space-y-1.5 font-mono text-[11px] text-slate-300">
                  {currentStage.lines.map((line) => (
                    <p key={line} className="leading-relaxed">
                      <span className="text-brand-400 mr-1.5">›</span>
                      {line}
                    </p>
                  ))}
                </div>
              </div>

              <p className="text-[11px] text-slate-400 border-t border-slate-800 pt-2.5">
                {currentStage.footer}
              </p>
            </div>
          </div>
        </div>
      </section>

      {liveApps.length > 0 && (
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base sm:text-lg font-bold text-slate-900">Live Pi App Pulse</h2>
              <p className="text-xs text-slate-500">
                Real-time community status before you spend Pi or connect your wallet
              </p>
            </div>
            <Link to="/directory" className="text-xs font-semibold text-brand-600 hover:underline">
              View Full Directory &amp; Leaderboard →
            </Link>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            {liveApps.map((app) => {
              const health = HEALTH_STYLE[app.health_status] || HEALTH_STYLE.operational;
              const ringColor =
                app.health_status === 'critical'
                  ? '#dc2626'
                  : app.health_status === 'degraded'
                    ? '#d97706'
                    : '#059669';
              return (
                <Link
                  key={app.id}
                  to={`/report/${app.reporting_slug}`}
                  className="ui-card p-4 space-y-3 hover:shadow-elevated transition flex flex-col justify-between"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="space-y-1.5 min-w-0">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${health.classes}`}
                      >
                        <span className={`h-1.5 w-1.5 rounded-full ${health.dot}`} />
                        {health.label}
                      </span>
                      <h3 className="font-bold text-slate-900 truncate">{app.name}</h3>
                      <p className="text-xs text-slate-600 line-clamp-2">
                        {app.description || 'Active Pi Ecosystem Portal'}
                      </p>
                    </div>
                    <RadialProgressRing
                      value={app.resolution_rate_pct}
                      label={`${app.name} resolution`}
                      size={48}
                      strokeColor={ringColor}
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-100">
                    <span className="text-slate-500 tabular-nums">
                      {app.total_reports} report(s) · {app.open_incidents} open
                    </span>
                    <span className="font-semibold text-brand-600">Pulse &amp; Report →</span>
                  </div>
                </Link>
              );
            })}
          </div>
        </section>
      )}

      <section className="space-y-4">
        <div>
          <h2 className="text-lg font-bold text-slate-900">How PiCare AI Works</h2>
          <p className="text-xs text-slate-500">
            End-to-end reliability loop for Pi developers and Pioneers
          </p>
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
