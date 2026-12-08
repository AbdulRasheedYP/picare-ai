export default function PrivacyPage() {
  return (
    <article className="rounded-2xl bg-white border border-slate-200 p-6 sm:p-8 space-y-4">
      <h1 className="text-2xl font-bold text-slate-900">Privacy Policy</h1>
      <p className="text-sm text-slate-600">
        PiCare AI collects only essential Pi identity details (Pi UID and username) and the issue
        descriptions or screenshots you explicitly submit to help application developers resolve
        reported problems.
      </p>
      <p className="text-sm text-slate-600">
        Optional device and browser details are collected only when you provide explicit consent on
        the reporting form. Sensitive tokens and personal identifiers are redacted before AI
        analysis, and EXIF metadata is stripped from uploaded screenshots.
      </p>
    </article>
  );
}
