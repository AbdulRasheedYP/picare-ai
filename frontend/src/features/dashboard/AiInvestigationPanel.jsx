const LIKELIHOOD_STYLES = {
  high: 'bg-indigo-100 text-indigo-800',
  medium: 'bg-slate-100 text-slate-700',
  low: 'bg-slate-100 text-slate-500',
};

export default function AiInvestigationPanel({ investigation, aiStatus }) {
  if (!investigation) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-900">AI Investigation</h3>
        <p className="text-sm text-slate-600">
          {aiStatus === 'failed'
            ? 'AI analysis did not complete for this report. Review customer details below.'
            : 'AI analysis is still processing for this report. Check back in a moment.'}
        </p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-slate-900">AI Investigation</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Model: <span className="font-mono">{investigation.model_name}</span> (
            {investigation.prompt_version})
          </p>
        </div>
        <span className="inline-flex items-center rounded-full bg-amber-50 border border-amber-200 px-3 py-1 text-xs font-semibold text-amber-800">
          AI suggestion — verify before fixing
        </span>
      </div>

      <div className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 space-y-1">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Structured Summary & Severity Reasoning
        </p>
        <p className="text-sm text-slate-800">{investigation.structured_summary}</p>
        <p className="text-xs text-slate-600 pt-1">
          Recommended severity:{' '}
          <strong className="capitalize">{investigation.recommended_severity}</strong> —{' '}
          {investigation.severity_reasoning}
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <section
          aria-label="Confirmed Facts"
          className="rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-sm font-semibold text-emerald-900">Confirmed Facts</h4>
            <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
              Observed
            </span>
          </div>
          {investigation.confirmed_facts?.length > 0 ? (
            <ul className="list-disc pl-5 space-y-1 text-sm text-emerald-950">
              {investigation.confirmed_facts.map((fact, idx) => (
                <li key={idx}>{fact}</li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-emerald-800">No explicit confirmed facts extracted.</p>
          )}
        </section>

        <section
          aria-label="AI Hypotheses"
          className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4 space-y-2"
        >
          <div className="flex items-center justify-between gap-2">
            <h4 className="text-sm font-semibold text-indigo-950">AI Hypotheses (Unverified)</h4>
            <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-800">
              Hypothesis
            </span>
          </div>
          {investigation.ai_hypotheses?.length > 0 ? (
            <ul className="space-y-2">
              {investigation.ai_hypotheses.map((hyp, idx) => (
                <li key={idx} className="rounded-lg bg-white/90 border border-indigo-100 p-2.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-900">{hyp.title}</span>
                    {hyp.likelihood && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold capitalize ${
                          LIKELIHOOD_STYLES[hyp.likelihood] || LIKELIHOOD_STYLES.medium
                        }`}
                      >
                        {hyp.likelihood} likelihood
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-600 mt-1">{hyp.reasoning}</p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-indigo-900">No hypotheses generated.</p>
          )}
        </section>
      </div>

      {investigation.missing_information?.length > 0 && (
        <div className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Missing Information
          </h4>
          <ul className="list-disc pl-5 text-sm text-slate-700 space-y-1">
            {investigation.missing_information.map((item, idx) => (
              <li key={idx}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <div className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Debugging Steps
          </h4>
          <ol className="list-decimal pl-5 text-xs text-slate-700 space-y-1">
            {investigation.debugging_steps?.map((step, idx) => (
              <li key={idx}>{step}</li>
            ))}
          </ol>
        </div>

        <div className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Potential Solutions
          </h4>
          <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
            {investigation.potential_solutions?.map((sol, idx) => (
              <li key={idx}>{sol}</li>
            ))}
          </ul>
        </div>

        <div className="space-y-1.5">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-600">
            Verification Checklist
          </h4>
          <ul className="list-disc pl-5 text-xs text-slate-700 space-y-1">
            {investigation.verification_checklist?.map((chk, idx) => (
              <li key={idx}>{chk}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
