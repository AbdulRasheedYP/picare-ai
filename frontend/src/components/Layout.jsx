import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Layout({ children }) {
  const { user, signOut } = useAuth();
  const { pathname } = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: '/directory', label: 'Directory' },
    ...(user ? [{ to: '/my-reports', label: 'My Reports' }] : []),
    { to: '/onboarding', label: 'Onboarding' },
    { to: '/privacy', label: 'Privacy' },
  ];

  const isActive = (to) => pathname === to || pathname.startsWith(`${to}/`);

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 overflow-x-hidden">
      <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 min-h-16 py-2.5 flex items-center justify-between gap-3">
          <Link
            to="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2.5 font-bold text-lg tracking-tight text-slate-900"
          >
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-brand-700 text-white shadow-sm">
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
            <div className="leading-tight">
              <span>PiCare AI</span>
              <span className="hidden sm:block text-[10px] font-medium uppercase tracking-wider text-slate-400">
                Issue Intelligence
              </span>
            </div>
          </Link>

          <nav className="hidden sm:flex items-center gap-1.5 text-sm font-medium">
            {navItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={`inline-flex items-center min-h-[44px] px-3.5 rounded-xl transition ${
                  isActive(item.to)
                    ? 'bg-brand-50 text-brand-700 font-semibold'
                    : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100/70'
                }`}
              >
                {item.label}
              </Link>
            ))}

            {user && (
              <div className="flex items-center gap-2.5 pl-3 ml-1.5 border-l border-slate-200">
                <div className="inline-flex items-center gap-2 rounded-full bg-slate-100 px-3 py-1.5">
                  <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-brand-600 text-[10px] font-bold uppercase text-white">
                    {user.pi_username?.[0] || 'P'}
                  </span>
                  <span className="text-xs font-mono font-medium text-slate-700">
                    @{user.pi_username}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={signOut}
                  className="inline-flex items-center min-h-[44px] px-3.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-100 transition"
                >
                  Sign Out
                </button>
              </div>
            )}
          </nav>

          <button
            type="button"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((prev) => !prev)}
            className="sm:hidden inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded-xl border border-slate-200 bg-white text-slate-700"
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
          <div className="sm:hidden border-t border-slate-200 bg-white px-4 py-3 space-y-1.5">
            {navItems.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center min-h-[44px] px-3.5 rounded-xl text-sm font-medium ${
                  isActive(item.to)
                    ? 'bg-brand-50 text-brand-700 font-semibold'
                    : 'text-slate-700 hover:bg-slate-50'
                }`}
              >
                {item.label}
              </Link>
            ))}
            {user && (
              <div className="pt-2 mt-2 border-t border-slate-100 flex items-center justify-between gap-2">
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

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-10">{children}</main>

      <footer className="border-t border-slate-200/80 bg-white">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-5 text-xs text-slate-500 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-slate-700">PiCare AI</span>
            <span>·</span>
            <span>Customer Issue Intelligence &amp; AI Triage</span>
          </div>
          <div className="flex items-center gap-4">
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
  );
}
