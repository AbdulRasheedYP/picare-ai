import { useState } from 'react';
import { addReportFollowup } from '../../api/reportingApi';
import { ErrorBanner } from '../../components/EmptyState';

export default function FollowupThread({ trackingRef, followups, reportStatus, onFollowupAdded }) {
  const [message, setMessage] = useState('');
  const [confirmResolved, setConfirmResolved] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const canConfirmResolved = reportStatus === 'resolved';

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const created = await addReportFollowup(trackingRef, {
        message: message.trim(),
        confirm_resolved: canConfirmResolved ? confirmResolved : false,
      });
      setMessage('');
      setConfirmResolved(false);
      onFollowupAdded?.(created, canConfirmResolved && confirmResolved);
    } catch (err) {
      setError(err.message || 'Could not post follow-up.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm">
      <h2 className="text-base font-semibold text-slate-900">Updates & Follow-Ups</h2>

      {followups.length === 0 ? (
        <p className="text-sm text-slate-500">
          No updates yet. You can add additional details below if needed.
        </p>
      ) : (
        <ul className="space-y-3">
          {followups.map((item) => (
            <li
              key={item.id}
              className={`rounded-lg border p-3.5 text-sm ${
                item.author_role === 'developer'
                  ? 'border-indigo-200 bg-indigo-50/50'
                  : 'border-slate-200 bg-slate-50'
              }`}
            >
              <div className="flex items-center justify-between gap-2 text-xs text-slate-500 mb-1">
                <span className="font-semibold text-slate-700 capitalize">
                  {item.author_role === 'developer' ? 'Developer Update' : 'You'}
                </span>
                <span>{new Date(item.created_at).toLocaleString()}</span>
              </div>
              <p className="text-slate-800 whitespace-pre-wrap">{item.message}</p>
            </li>
          ))}
        </ul>
      )}

      <ErrorBanner message={error} />

      <form onSubmit={handleSubmit} className="space-y-3 pt-2 border-t border-slate-200">
        <div>
          <label htmlFor="followup-message" className="block text-xs font-medium text-slate-700">
            Add additional details or reply
          </label>
          <textarea
            id="followup-message"
            rows={3}
            required
            minLength={1}
            maxLength={3000}
            placeholder="Share extra steps, screenshots info, or confirm if the fix worked..."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm"
          />
        </div>

        {canConfirmResolved && (
          <label className="flex items-center gap-3 min-h-[44px] rounded-lg border border-emerald-200 bg-emerald-50 px-3 text-xs font-medium text-emerald-900">
            <input
              type="checkbox"
              checked={confirmResolved}
              onChange={(e) => setConfirmResolved(e.target.checked)}
              className="h-5 w-5 rounded border-emerald-400"
            />
            <span>Confirm that this issue is resolved for me</span>
          </label>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
        >
          {submitting ? 'Sending...' : 'Send Update'}
        </button>
      </form>
    </section>
  );
}
