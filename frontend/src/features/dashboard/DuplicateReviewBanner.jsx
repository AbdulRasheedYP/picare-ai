import { useState } from 'react';
import { resolveDuplicateDecision } from '../../api/dashboardApi';

export default function DuplicateReviewBanner({
  appId,
  report,
  otherIncidents = [],
  canWrite = false,
  onResolved,
  onError,
}) {
  const [targetIncidentId, setTargetIncidentId] = useState(otherIncidents[0]?.id || '');
  const [submitting, setSubmitting] = useState(false);

  if (!report || !canWrite) {
    return null;
  }

  const isNeedsReview = report.duplicate_review_status === 'needs_review';
  const confidencePct =
    report.duplicate_confidence != null ? Math.round(report.duplicate_confidence * 100) : null;

  const handleDecision = async (decision) => {
    if (decision === 'merge_into' && !targetIncidentId) {
      return;
    }
    setSubmitting(true);
    onError?.(null);
    try {
      const payload =
        decision === 'merge_into'
          ? { decision, target_incident_id: targetIncidentId }
          : { decision };
      const res = await resolveDuplicateDecision(appId, report.id, payload);
      await onResolved?.(res, decision);
    } catch (err) {
      onError?.(err.message || 'Unable to save duplicate decision.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className={`rounded-xl border p-4 space-y-3 ${
        isNeedsReview ? 'border-amber-300 bg-amber-50/70' : 'border-slate-200 bg-slate-50'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-700">
            {isNeedsReview ? 'Duplicate Review Needed' : 'Incident Grouping Controls'}
          </p>
          <p className="text-xs text-slate-600 mt-0.5">
            {confidencePct != null
              ? `Semantic similarity confidence: ${confidencePct}%`
              : `Review status: ${report.duplicate_review_status}`}
          </p>
        </div>
        <span className="rounded-full bg-white border border-slate-200 px-2.5 py-0.5 text-xs font-mono text-slate-700">
          {report.duplicate_review_status}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {isNeedsReview && (
          <button
            type="button"
            disabled={submitting}
            onClick={() => handleDecision('confirm')}
            className="min-h-[44px] px-4 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700 disabled:opacity-50"
          >
            Confirm Same Incident
          </button>
        )}

        <button
          type="button"
          disabled={submitting}
          onClick={() => handleDecision('split_new')}
          className="min-h-[44px] px-4 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
        >
          Split to New Incident
        </button>

        {otherIncidents.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label={`Select target incident to merge report ${report.tracking_ref}`}
              value={targetIncidentId}
              onChange={(e) => setTargetIncidentId(e.target.value)}
              className="min-h-[44px] max-w-[240px] rounded-lg border border-slate-300 bg-white px-2.5 text-xs"
            >
              {otherIncidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.title}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={submitting || !targetIncidentId}
              onClick={() => handleDecision('merge_into')}
              className="min-h-[44px] px-4 rounded-lg bg-indigo-600 text-white text-xs font-semibold hover:bg-indigo-700 disabled:opacity-50"
            >
              Merge Into Selected
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
