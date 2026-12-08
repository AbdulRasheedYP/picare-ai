export default function LandingPage() {
  return (
    <section className="space-y-8">
      <div className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-10 shadow-sm">
        <span className="inline-block rounded-full bg-brand-50 text-brand-700 text-xs font-semibold px-3 py-1">
          Pi Ecosystem Issue Intelligence
        </span>
        <h1 className="mt-4 text-2xl sm:text-4xl font-bold tracking-tight text-slate-900">
          Turn user bug reports into structured developer intelligence.
        </h1>
        <p className="mt-3 text-slate-600 max-w-2xl text-sm sm:text-base">
          PiCare AI helps Pi application developers and businesses collect customer issues via a
          dedicated Reporting Portal, group duplicates automatically, and investigate root causes
          with AI assistance.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Simple Reporting Portal</h2>
          <p className="mt-1 text-sm text-slate-600">
            Share one link in your Pi app so Pioneers can report bugs with screenshots in seconds.
          </p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Duplicate Grouping</h2>
          <p className="mt-1 text-sm text-slate-600">
            Semantic similarity groups recurring complaints into shared incidents automatically.
          </p>
        </div>
        <div className="rounded-xl bg-white border border-slate-200 p-5">
          <h2 className="font-semibold text-slate-900">Actionable Investigation</h2>
          <p className="mt-1 text-sm text-slate-600">
            Separates confirmed facts from AI hypotheses and generates verification checklists.
          </p>
        </div>
      </div>
    </section>
  );
}
