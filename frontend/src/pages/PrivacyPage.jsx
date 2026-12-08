const PRIVACY_SECTIONS = [
  {
    num: '01',
    title: '1. Data We Collect',
    badge: 'Pi Auth Only',
    body: [
      'PiCare AI uses official Pi Network authentication and collects only your verified Pi UID and Pi username (`@username`) alongside the issue title, description, reproduction steps, and optional screenshots you explicitly submit.',
      'We never collect email addresses, passwords, Pi wallet passphrases, private keys, or background telemetry without your action. Technical device/browser information is included strictly when you enable the explicit consent checkbox on a Reporting Portal form.',
    ],
  },
  {
    num: '02',
    title: '2. Screenshot Hardening & Storage',
    badge: 'EXIF Stripped',
    body: [
      'Uploaded images (PNG, JPEG, or WebP up to 5 MB, maximum 3 per report) are validated by file magic bytes, stripped of EXIF/GPS location metadata before storage, and saved under randomized UUID keys. Screenshots are served only through authenticated owner or authorized application-team endpoints—never via public static directories.',
    ],
  },
  {
    num: '03',
    title: '3. AI Processing & Secret Redaction',
    badge: 'Zero-Trust AI',
    body: [
      'Before report text is sent to AI investigation models to extract confirmed facts, detect duplicate incidents, and draft debugging checklists, automated redaction filters mask detected tokens, API keys, mnemonic passphrases, emails, and phone numbers. AI outputs explicitly distinguish verified report facts from unverified hypotheses.',
    ],
  },
  {
    num: '04',
    title: '4. Strict Multi-Tenant Isolation',
    badge: 'App-Scoped RBAC',
    body: [
      'Each registered Pi application operates inside an isolated data boundary scoped by `application_id`. Only authorized team members of that application can inspect its dashboard, internal engineering notes, and linked reports, and Pioneers can view only the reports they personally submitted.',
    ],
  },
  {
    num: '05',
    title: '5. Retention, Deletion & Contact',
    badge: 'Pioneer Control',
    spanFull: true,
    body: [
      'Reports, screenshots, and audit records are retained to track incident resolution and verify fixes. You may request export or deletion of your submitted personal report data through the respective Pi application administrator or by contacting the PiCare AI privacy team via your organization owner console.',
    ],
  },
];

export default function PrivacyPage() {
  return (
    <article className="space-y-5">
      <header className="ui-card p-5 sm:p-6 bg-gradient-to-br from-white via-white to-brand-50/40 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1.5 max-w-2xl">
          <span className="inline-flex items-center rounded-full bg-brand-50 border border-brand-100 text-brand-700 text-[11px] font-semibold px-2.5 py-0.5">
            Pi Network &amp; Privacy Compliance
          </span>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
            Privacy Policy
          </h1>
          <p className="text-xs text-slate-500">
            Last updated: December 2026 — Applies to PiCare AI Reporting Portals, Customer Issue
            Tracking, and Developer Workspaces.
          </p>
        </div>

        <div className="grid grid-cols-3 gap-2.5 shrink-0 w-full sm:w-auto">
          <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-center">
            <p className="text-[10px] font-bold uppercase text-slate-400">Passphrases</p>
            <p className="text-sm font-extrabold text-emerald-700">Never Asked</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-center">
            <p className="text-[10px] font-bold uppercase text-slate-400">Metadata</p>
            <p className="text-sm font-extrabold text-brand-700">EXIF Stripped</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-center">
            <p className="text-[10px] font-bold uppercase text-slate-400">Tenancy</p>
            <p className="text-sm font-extrabold text-slate-900">App-Isolated</p>
          </div>
        </div>
      </header>

      <div className="grid gap-4 md:grid-cols-2">
        {PRIVACY_SECTIONS.map((sec) => (
          <section
            key={sec.num}
            className={`ui-card p-5 space-y-2.5 ${sec.spanFull ? 'md:col-span-2' : ''}`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-xs font-bold text-brand-700">
                  {sec.num}
                </span>
                <h2 className="text-base font-bold text-slate-900">{sec.title}</h2>
              </div>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-bold uppercase text-slate-600 shrink-0">
                {sec.badge}
              </span>
            </div>
            {sec.body.map((para) => (
              <p key={para} className="text-sm text-slate-600 leading-relaxed">
                {para}
              </p>
            ))}
          </section>
        ))}
      </div>
    </article>
  );
}
