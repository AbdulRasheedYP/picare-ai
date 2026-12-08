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
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={handlePiSignIn}
          disabled={submitting}
          className="inline-flex items-center justify-center min-h-[44px] px-5 py-2.5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
        >
          {submitting ? 'Signing in...' : label}
        </button>

        {devMockEnabled && (
          <button
            type="button"
            onClick={() => setShowDevForm((prev) => !prev)}
            className="inline-flex items-center justify-center min-h-[44px] px-4 py-2 rounded-lg border border-slate-300 bg-white text-slate-700 text-xs font-medium hover:bg-slate-50"
          >
            {showDevForm ? 'Hide Dev Login' : 'Dev Mock Login'}
          </button>
        )}
      </div>

      {devMockEnabled && showDevForm && (
        <form
          onSubmit={handleDevSignIn}
          className="flex flex-wrap items-end gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3"
        >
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
              className="mt-1 w-full min-h-[44px] rounded-md border border-amber-300 bg-white px-3 text-sm"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="min-h-[44px] px-4 rounded-md bg-amber-600 text-white text-xs font-semibold hover:bg-amber-700 disabled:opacity-50"
          >
            Continue (Dev)
          </button>
        </form>
      )}

      {displayError && (
        <p role="alert" className="text-xs text-red-600">
          {displayError}
        </p>
      )}
    </div>
  );
}
