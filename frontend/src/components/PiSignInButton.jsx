import { useState } from 'react';
import { useAuth } from '../context/AuthContext';

export default function PiSignInButton({ label = 'Sign in with Pi', className = '' }) {
  const { signInWithPi, signInDevMock, devMockEnabled, error } = useAuth();
  const [submitting, setSubmitting] = useState(false);
  const [showDevForm, setShowDevForm] = useState(false);
  const [devUsername, setDevUsername] = useState('dev_pioneer');
  const [localError, setLocalError] = useState(null);

  const handlePiSignIn = async () => {
    setSubmitting(true);
    setLocalError(null);
    try {
      await signInWithPi();
    } catch (err) {
      setLocalError(err.message || 'Unable to sign in with Pi.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDevSignIn = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setLocalError(null);
    try {
      const cleanName = devUsername.trim();
      await signInDevMock(`dev_${cleanName}`, cleanName);
    } catch (err) {
      setLocalError(err.message || 'Unable to sign in with dev mock.');
    } finally {
      setSubmitting(false);
    }
  };

  const displayError = localError || error;

  return (
    <div className={`space-y-3 ${className}`}>
      <div className="flex flex-wrap items-center gap-2.5">
        <button
          type="button"
          onClick={handlePiSignIn}
          disabled={submitting}
          className="ui-btn-primary"
        >
          <svg
            className="h-4 w-4"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            aria-hidden="true"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              d="M15 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
            />
          </svg>
          <span>{submitting ? 'Signing in...' : label}</span>
        </button>

        {devMockEnabled && (
          <button
            type="button"
            onClick={() => setShowDevForm((prev) => !prev)}
            className="ui-btn-secondary text-xs"
          >
            {showDevForm ? 'Hide Dev Login' : 'Dev Mock Login'}
          </button>
        )}
      </div>

      {devMockEnabled && showDevForm && (
        <form
          onSubmit={handleDevSignIn}
          className="rounded-xl border border-amber-200 bg-amber-50/80 p-4 space-y-3 max-w-md shadow-sm"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-amber-900">Local Development Sign-In</span>
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-amber-800">
              Dev Only
            </span>
          </div>
          <div className="flex flex-wrap items-end gap-2">
            <div className="flex-1 min-w-[180px]">
              <label htmlFor="dev-pi-username" className="block text-xs font-medium text-amber-900">
                Dev Pi Username
              </label>
              <input
                id="dev-pi-username"
                type="text"
                required
                minLength={2}
                value={devUsername}
                onChange={(e) => setDevUsername(e.target.value)}
                className="mt-1 w-full min-h-[44px] rounded-xl border border-amber-300 bg-white px-3 text-sm focus:border-amber-500 focus:outline-none focus:ring-2 focus:ring-amber-500/20"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="min-h-[44px] px-4 rounded-xl bg-amber-600 text-white text-xs font-semibold shadow-sm hover:bg-amber-700 disabled:opacity-50"
            >
              Continue (Dev)
            </button>
          </div>
        </form>
      )}

      {displayError && (
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          {displayError}
        </p>
      )}
    </div>
  );
}
