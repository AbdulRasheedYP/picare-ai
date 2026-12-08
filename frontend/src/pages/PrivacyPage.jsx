export default function PrivacyPage() {
  return (
    <article className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-8 space-y-6 shadow-sm">
      <header className="space-y-2 border-b border-slate-100 pb-4">
        <span className="inline-block rounded-full bg-brand-50 text-brand-700 text-xs font-semibold px-3 py-1">
          Pi Network &amp; Privacy Compliance
        </span>
        <h1 className="text-2xl sm:text-3xl font-bold text-slate-900">Privacy Policy</h1>
        <p className="text-xs text-slate-500">
          Last updated: December 2026 — Applies to PiCare AI Reporting Portals, Customer Issue
          Tracking, and Developer Workspaces.
        </p>
      </header>

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-slate-900">1. Data We Collect</h2>
        <p className="text-sm text-slate-600">
          PiCare AI uses official Pi Network authentication and collects only your verified Pi UID
          and Pi username (`@username`) alongside the issue title, description, reproduction steps,
          and optional screenshots you explicitly submit.
        </p>
        <p className="text-sm text-slate-600">
          We never collect email addresses, passwords, Pi wallet passphrases, private keys, or
          background telemetry without your action. Technical device/browser information is included
          strictly when you enable the explicit consent checkbox on a Reporting Portal form.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-slate-900">
          2. Screenshot Hardening &amp; Storage
        </h2>
        <p className="text-sm text-slate-600">
          Uploaded images (PNG, JPEG, or WebP up to 5 MB, maximum 3 per report) are validated by
          file magic bytes, stripped of EXIF/GPS location metadata before storage, and saved under
          randomized UUID keys. Screenshots are served only through authenticated owner or
          authorized application-team endpoints—never via public static directories.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-slate-900">
          3. AI Processing &amp; Secret Redaction
        </h2>
        <p className="text-sm text-slate-600">
          Before report text is sent to AI investigation models to extract confirmed facts, detect
          duplicate incidents, and draft debugging checklists, automated redaction filters mask
          detected tokens, API keys, mnemonic passphrases, emails, and phone numbers. AI outputs
          explicitly distinguish verified report facts from unverified hypotheses.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-slate-900">4. Strict Multi-Tenant Isolation</h2>
        <p className="text-sm text-slate-600">
          Each registered Pi application operates inside an isolated data boundary scoped by
          `application_id`. Only authorized team members of that application can inspect its
          dashboard, internal engineering notes, and linked reports, and Pioneers can view only the
          reports they personally submitted.
        </p>
      </section>

      <section className="space-y-2">
        <h2 className="text-base font-semibold text-slate-900">
          5. Retention, Deletion &amp; Contact
        </h2>
        <p className="text-sm text-slate-600">
          Reports, screenshots, and audit records are retained to track incident resolution and
          verify fixes. You may request export or deletion of your submitted personal report data
          through the respective Pi application administrator or by contacting the PiCare AI privacy
          team via your organization owner console.
        </p>
      </section>
    </article>
  );
}
