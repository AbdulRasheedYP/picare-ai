import { useState } from 'react';
import { Link } from 'react-router-dom';

export default function ReportSuccessCard({ result, appName }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard?.writeText(result.tracking_ref);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="rounded-2xl border border-emerald-200 bg-white p-6 sm:p-8 space-y-5 shadow-sm">
      <div className="space-y-1">
        <span className="inline-block rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold px-3 py-1">
          Report Submitted
        </span>
        <h2 className="text-xl font-bold text-slate-900 pt-1">
          Thank you! Your report for {appName} was received.
        </h2>
        <p className="text-sm text-slate-600">
          PiCare AI is analyzing your submission now. Save your tracking reference below to check
          progress and developer updates anytime.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-medium text-slate-500">Tracking Reference</p>
          <p className="text-lg font-mono font-bold text-slate-900">{result.tracking_ref}</p>
        </div>
        <button
          type="button"
          onClick={handleCopy}
          className="min-h-[44px] px-4 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-100"
        >
          {copied ? 'Copied!' : 'Copy Reference'}
        </button>
      </div>

      <div className="flex flex-wrap gap-3">
        <Link
          to={`/track/${result.tracking_ref}`}
          className="inline-flex items-center min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700"
        >
          Track Report Progress
        </Link>
        <Link
          to="/my-reports"
          className="inline-flex items-center min-h-[44px] px-5 rounded-lg border border-slate-300 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          View All My Reports
        </Link>
      </div>
    </div>
  );
}
