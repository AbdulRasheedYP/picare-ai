import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Layout({ children }) {
  const { user, signOut } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      <header className="bg-white border-b border-slate-200">
        <div className="max-w-5xl mx-auto px-4 min-h-16 py-2 flex flex-wrap items-center justify-between gap-3">
          <Link to="/" className="flex items-center gap-2 font-bold text-lg text-slate-900">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white text-sm">
              PC
            </span>
            <span>PiCare AI</span>
          </Link>

          <nav className="flex flex-wrap items-center gap-2 text-sm font-medium">
            {user && (
              <Link
                to="/my-reports"
                className="inline-flex items-center min-h-[44px] px-3 text-slate-700 hover:text-slate-900"
              >
                My Reports
              </Link>
            )}
            <Link
              to="/onboarding"
              className="inline-flex items-center min-h-[44px] px-3 text-slate-700 hover:text-slate-900"
            >
              Onboarding
            </Link>
            <Link
              to="/privacy"
              className="inline-flex items-center min-h-[44px] px-3 text-slate-600 hover:text-slate-900"
            >
              Privacy
            </Link>

            {user && (
              <div className="flex items-center gap-2 pl-2 border-l border-slate-200">
                <span className="text-xs font-mono text-slate-700">@{user.pi_username}</span>
                <button
                  type="button"
                  onClick={signOut}
                  className="min-h-[44px] px-3 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Sign Out
                </button>
              </div>
            )}
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 py-8">{children}</main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-4 py-4 text-xs text-slate-500 flex flex-wrap justify-between gap-2">
          <span>PiCare AI — Issue Intelligence Platform</span>
          <Link to="/privacy" className="hover:underline">
            Privacy Policy
          </Link>
        </div>
      </footer>
    </div>
  );
}
