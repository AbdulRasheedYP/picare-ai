import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { listOrgApplications } from '../api/tenancyApi';
import { useAuth } from '../context/AuthContext';

function NavIcon({ name }) {
  const cls = 'h-4 w-4 shrink-0';
  switch (name) {
    case 'home':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M3 10.5L12 3l9 7.5V20a1 1 0 01-1 1h-5.5v-6h-5v6H4a1 1 0 01-1-1v-9.5z"
          />
        </svg>
      );
    case 'directory':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h10" />
        </svg>
      );
    case 'pulse':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M3 12h4l3-7 4 14 3-7h4" />
        </svg>
      );
    case 'trophy':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M8 21h8m-4-4v4M6 4h12v4a6 6 0 11-12 0V4zm-2 2h2m12 0h2"
          />
        </svg>
      );
    case 'reports':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
          />
        </svg>
      );
    case 'onboarding':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 4v16m8-8H4" />
        </svg>
      );
    case 'dashboard':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M4 5a1 1 0 011-1h4a1 1 0 011 1v6a1 1 0 01-1 1H5a1 1 0 01-1-1V5zm10 0a1 1 0 011-1h4a1 1 0 011 1v3a1 1 0 01-1 1h-4a1 1 0 01-1-1V5zM4 16a1 1 0 011-1h4a1 1 0 011 1v3a1 1 0 01-1 1H5a1 1 0 01-1-1v-3zm10-3a1 1 0 011-1h4a1 1 0 011 1v6a1 1 0 01-1 1h-4a1 1 0 01-1-1v-6z"
          />
        </svg>
      );
    case 'settings':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"
          />
          <circle cx="12" cy="12" r="3" />
        </svg>
      );
    case 'users':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M17 20h5v-2a4 4 0 00-4-4h-1m-4 6H2v-2a4 4 0 014-4h7a4 4 0 014 4v2zm-6-9a4 4 0 110-8 4 4 0 010 8zm6-1a3 3 0 100-6 3 3 0 000 6z"
          />
        </svg>
      );
    case 'billing':
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <rect x="2" y="5" width="20" height="14" rx="2" />
          <path strokeLinecap="round" strokeLinejoin="round" d="M2 10h20" />
        </svg>
      );
    default:
      return (
        <svg className={cls} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 3l7 4v5c0 4.5-3 8.2-7 9-4-.8-7-4.5-7-9V7l7-4z"
          />
        </svg>
      );
  }
}

function BrandMark({ onClick }) {
  return (
    <Link
      to="/"
      onClick={onClick}
      className="flex items-center gap-2.5 font-bold text-lg tracking-tight text-slate-900"
    >
      <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-brand-700 text-white shadow-sm">
        <svg
          className="h-5 w-5"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M12 3l7 4v5c0 4.5-3 8.2-7 9-4-.8-7-4.5-7-9V7l7-4z"
          />
          <path strokeLinecap="round" strokeLinejoin="round" d="M9.5 12.5l1.8 1.8 3.7-4" />
        </svg>
      </span>
      <div className="leading-tight min-w-0">
        <span className="block truncate">PiCare AI</span>
        <span className="block text-[10px] font-medium uppercase tracking-wider text-slate-400">
          Issue Intelligence
        </span>
      </div>
    </Link>
  );
}

function getPageLabel(pathname, search) {
  if (pathname === '/') return 'Overview & Workspaces';
  if (pathname.startsWith('/directory')) {
    const tab = new URLSearchParams(search).get('tab');
    if (tab === 'pulse') return 'Pi Ecosystem · Live Pulse & Analytics';
    if (tab === 'leaderboard') return 'Pi Ecosystem · Bug Hunter Leaderboard';
    return 'Pi Ecosystem · App Directory';
  }
  if (pathname.startsWith('/report/')) return 'Live App Pulse & Issue Portal';
  if (pathname.startsWith('/onboarding')) return 'Developer Onboarding & Setup';
  if (pathname.startsWith('/my-reports') || pathname.startsWith('/track/')) {
    return 'Pioneer Issue Tracking';
  }
  if (pathname.startsWith('/settings')) {
    const tab = new URLSearchParams(search).get('tab');
    if (tab === 'roles') return 'Settings · Team & Roles';
    if (tab === 'billing') return 'Settings · Plan & Pi Billing';
    return 'Settings · General & App';
  }
  if (pathname.includes('/incidents/')) return 'AI Incident Workspace';
  if (pathname.includes('/settings')) return 'Application Settings & Pi Plan';
  if (pathname.includes('/dashboard')) return 'Developer Reliability Dashboard';
  if (pathname.startsWith('/privacy')) return 'Privacy & Security Policy';
  return 'PiCare AI';
}

export default function Layout({ children }) {
  const { user, organizations, signOut } = useAuth();
  const { pathname, search } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarApps, setSidebarApps] = useState([]);

  const appMatch = pathname.match(/^\/apps\/([^/]+)/);
  const routeAppId = appMatch?.[1] || null;
  const primaryOrgId = organizations?.[0]?.organization_id || null;

  useEffect(() => {
    if (!user || !primaryOrgId) {
      setSidebarApps([]);
      return;
    }
    let mounted = true;
    listOrgApplications(primaryOrgId)
      .then((list) => {
        if (mounted) {
          setSidebarApps(Array.isArray(list) ? list : []);
        }
      })
      .catch(() => {
        if (mounted) {
          setSidebarApps([]);
        }
      });
    return () => {
      mounted = false;
    };
  }, [user, primaryOrgId]);

  const effectiveAppId = routeAppId || sidebarApps[0]?.id || null;
  const effectiveApp = sidebarApps.find((a) => a.id === effectiveAppId) || sidebarApps[0] || null;
  const dashboardHref = effectiveAppId ? `/apps/${effectiveAppId}/dashboard` : '/';
  const currentTab = new URLSearchParams(search).get('tab');
  const directoryTab = currentTab || 'apps';
  const settingsTab = currentTab || 'general';

  const workspaceMenu = [
    {
      id: 'dashboard',
      to: dashboardHref,
      label: 'Dashboard',
      icon: 'dashboard',
    },
    ...(effectiveAppId
      ? [
          {
            id: 'workspaces',
            to: '/',
            label: 'Workspaces',
            icon: 'home',
          },
        ]
      : []),
    ...(user
      ? [{ id: 'my-reports', to: '/my-reports', label: 'My Reports', icon: 'reports' }]
      : []),
    {
      id: 'onboarding',
      to: '/onboarding',
      label: 'Onboarding',
      icon: 'onboarding',
    },
  ];

  const ecosystemMenu = [
    { id: 'dir-apps', to: '/directory', label: 'App Directory', icon: 'directory' },
    { id: 'dir-pulse', to: '/directory?tab=pulse', label: 'Live Pulse', icon: 'pulse' },
    { id: 'dir-leaders', to: '/directory?tab=leaderboard', label: 'Bug Hunters', icon: 'trophy' },
  ];

  const settingsMenu = [
    { id: 'set-general', to: '/settings', label: 'General & App', icon: 'settings' },
    { id: 'set-roles', to: '/settings?tab=roles', label: 'Team & Roles', icon: 'users' },
    { id: 'set-billing', to: '/settings?tab=billing', label: 'Plan & Pi Billing', icon: 'billing' },
    { id: 'privacy', to: '/privacy', label: 'Privacy', icon: 'privacy' },
  ];

  const isActive = (item) => {
    switch (item.id) {
      case 'dashboard':
        return effectiveAppId
          ? /^\/apps\/[^/]+\/(dashboard|incidents)/.test(pathname)
          : pathname === '/';
      case 'workspaces':
        return pathname === '/';
      case 'set-general':
        return (
          (pathname === '/settings' && settingsTab === 'general') ||
          /^\/apps\/[^/]+\/settings/.test(pathname)
        );
      case 'set-roles':
        return pathname === '/settings' && settingsTab === 'roles';
      case 'set-billing':
        return pathname === '/settings' && settingsTab === 'billing';
      case 'dir-apps':
        return pathname === '/directory' && directoryTab === 'apps';
      case 'dir-pulse':
        return pathname === '/directory' && directoryTab === 'pulse';
      case 'dir-leaders':
        return pathname === '/directory' && directoryTab === 'leaderboard';
      default:
        return pathname === item.to || pathname.startsWith(`${item.to}/`);
    }
  };

  const renderLink = (item, closeOnClick = false) => {
    const active = isActive(item);
    return (
      <Link
        key={item.id}
        to={item.to}
        onClick={closeOnClick ? () => setMobileOpen(false) : undefined}
        className={`flex items-center gap-3 min-h-[40px] px-3 rounded-xl text-sm font-medium transition ${
          active
            ? 'bg-brand-50 text-brand-700 font-semibold border border-brand-100 shadow-sm'
            : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100/80 border border-transparent'
        }`}
      >
        <NavIcon name={item.icon} />
        <span className="truncate">{item.label}</span>
      </Link>
    );
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 overflow-x-hidden flex flex-col lg:flex-row">
      <aside
        aria-label="Primary Sidebar Navigation"
        className="hidden lg:flex lg:flex-col lg:w-64 lg:fixed lg:inset-y-0 lg:left-0 border-r border-slate-200/80 bg-white z-30"
      >
        <div className="h-16 px-5 border-b border-slate-100 flex items-center">
          <BrandMark />
        </div>

        <nav className="flex-1 overflow-y-auto px-3.5 py-4 space-y-5">
          <div className="space-y-1">
            <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              {effectiveApp?.name || 'Workspace'}
            </p>
            {workspaceMenu.map((item) => renderLink(item, false))}
          </div>

          <div className="space-y-1 pt-2 border-t border-slate-100">
            <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Pi Ecosystem
            </p>
            {ecosystemMenu.map((item) => renderLink(item, false))}
          </div>

          <div className="space-y-1 pt-2 border-t border-slate-100">
            <p className="px-3 pb-1 text-[10px] font-bold uppercase tracking-wider text-slate-400">
              Settings
            </p>
            {settingsMenu.map((item) => renderLink(item, false))}
          </div>
        </nav>

        <div className="p-3.5 border-t border-slate-100 bg-slate-50/70">
          {user ? (
            <div className="space-y-2.5">
              <div className="flex items-center gap-2.5 px-1">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-xs font-bold uppercase text-white">
                  {user.pi_username?.[0] || 'P'}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-mono font-semibold text-slate-800 truncate">
                    @{user.pi_username}
                  </p>
                  <p className="text-[10px] text-emerald-700 font-medium">Pi Session Active</p>
                </div>
              </div>
              <button
                type="button"
                onClick={signOut}
                className="w-full min-h-[38px] rounded-xl border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-100 transition"
              >
                Sign Out
              </button>
            </div>
          ) : (
            <div className="rounded-xl border border-slate-200 bg-white p-3 space-y-1.5">
              <p className="text-[11px] font-semibold text-slate-800">Pi Network Verified</p>
              <p className="text-[11px] text-slate-500 leading-snug">
                Sign in with Pi Browser to submit reports or manage dashboards.
              </p>
            </div>
          )}
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0 lg:pl-64">
        <header className="lg:hidden sticky top-0 z-30 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
          <div className="px-4 min-h-14 py-2 flex items-center justify-between gap-3">
            <BrandMark onClick={() => setMobileOpen(false)} />

            <button
              type="button"
              aria-label="Toggle navigation menu"
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen((prev) => !prev)}
              className="inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded-xl border border-slate-200 bg-white text-slate-700"
            >
              <svg
                className="h-5 w-5"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                aria-hidden="true"
              >
                {mobileOpen ? (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
                ) : (
                  <path strokeLinecap="round" strokeLinejoin="round" d="M4 6h16M4 12h16M4 18h16" />
                )}
              </svg>
            </button>
          </div>

          {mobileOpen && (
            <div className="border-t border-slate-200 bg-white px-4 py-3 space-y-3">
              <div className="space-y-1">{workspaceMenu.map((item) => renderLink(item, true))}</div>
              <div className="space-y-1 pt-2 border-t border-slate-100">
                {ecosystemMenu.map((item) => renderLink(item, true))}
              </div>
              <div className="space-y-1 pt-2 border-t border-slate-100">
                {settingsMenu.map((item) => renderLink(item, true))}
              </div>
              {user && (
                <div className="pt-2 border-t border-slate-100 flex items-center justify-between gap-2">
                  <span className="text-xs font-mono text-slate-700">@{user.pi_username}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setMobileOpen(false);
                      signOut();
                    }}
                    className="min-h-[44px] px-4 rounded-xl border border-slate-300 text-xs font-semibold text-slate-700"
                  >
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          )}
        </header>

        <div className="hidden lg:flex h-14 items-center justify-between px-6 lg:px-8 border-b border-slate-200/70 bg-white/80 backdrop-blur-md sticky top-0 z-20">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-600">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>{getPageLabel(pathname, search)}</span>
          </div>
          <span className="text-[11px] font-medium text-slate-400">
            Pi Ecosystem Reliability Layer
          </span>
        </div>

        <main className="flex-1 w-full max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-5 sm:py-6 min-w-0">
          {children}
        </main>

        <footer className="border-t border-slate-200/80 bg-white">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 text-xs text-slate-500 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-700">PiCare AI</span>
              <span>·</span>
              <span>Customer Issue Intelligence &amp; AI Triage</span>
            </div>
            <div className="flex items-center gap-4">
              <Link to="/directory" className="hover:text-slate-800 hover:underline">
                Directory
              </Link>
              <Link to="/onboarding" className="hover:text-slate-800 hover:underline">
                Developer Console
              </Link>
              <Link to="/privacy" className="hover:text-slate-800 hover:underline">
                Privacy Policy
              </Link>
            </div>
          </div>
        </footer>
      </div>
    </div>
  );
}
