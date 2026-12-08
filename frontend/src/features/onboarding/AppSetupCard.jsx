import { useState } from 'react';
import { Link } from 'react-router-dom';
import { createApplication } from '../../api/tenancyApi';
import { ErrorBanner } from '../../components/EmptyState';

function slugify(value) {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export function AppCard({ app }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard?.writeText(app.reporting_url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="ui-card min-w-0 overflow-hidden p-5 space-y-4 flex flex-col justify-between transition hover:shadow-elevated">
      <div className="space-y-3 min-w-0">
        <div className="flex flex-wrap items-start justify-between gap-2 min-w-0">
          <div className="min-w-0 flex-1">
            <h3 className="text-base font-bold text-slate-900 break-words">{app.name}</h3>
            <p className="text-xs font-mono text-slate-500 mt-0.5 truncate">{app.app_identifier}</p>
          </div>
          <span
            className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              app.is_active
                ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                : 'bg-slate-100 text-slate-600 border border-slate-200'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                app.is_active ? 'bg-emerald-500' : 'bg-slate-400'
              }`}
            />
            {app.is_active ? 'Active' : 'Paused'}
          </span>
        </div>

        {app.description && <p className="text-sm text-slate-600">{app.description}</p>}

        <div className="rounded-xl bg-slate-50 border border-slate-200/80 p-3 space-y-1.5 min-w-0">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
            Customer Reporting Portal Link
          </p>
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <code className="flex-1 min-w-0 truncate text-xs font-mono text-slate-800">
              {app.reporting_url}
            </code>
            <button
              type="button"
              onClick={handleCopy}
              className="min-h-[44px] shrink-0 px-3.5 rounded-xl border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-100 transition"
            >
              {copied ? 'Copied!' : 'Copy Link'}
            </button>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 pt-1 min-w-0">
        <Link
          to={`/apps/${app.id}/dashboard`}
          className="ui-btn-primary text-xs px-4 w-full sm:w-auto sm:flex-1"
        >
          Open Dashboard
        </Link>
        <Link
          to={`/report/${app.reporting_slug}`}
          className="ui-btn-secondary text-xs px-3.5 flex-1 sm:flex-initial text-center"
        >
          Preview Portal
        </Link>
        <Link
          to={`/apps/${app.id}/settings`}
          className="ui-btn-secondary text-xs px-3.5 flex-1 sm:flex-initial text-center"
        >
          Settings
        </Link>
      </div>
    </div>
  );
}

export default function AppSetupCard({ organizationId, onCreated, onBack = null }) {
  const [name, setName] = useState('');
  const [reportingSlug, setReportingSlug] = useState('');
  const [slugEdited, setSlugEdited] = useState(false);
  const [description, setDescription] = useState('');
  const [piAppUrl, setPiAppUrl] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleNameChange = (value) => {
    setName(value);
    if (!slugEdited) {
      setReportingSlug(slugify(value));
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const app = await createApplication(organizationId, {
        name: name.trim(),
        description: description.trim(),
        pi_app_url: piAppUrl.trim() || null,
        reporting_slug: reportingSlug.trim(),
      });
      setName('');
      setReportingSlug('');
      setSlugEdited(false);
      setDescription('');
      setPiAppUrl('');
      onCreated?.(app);
    } catch (err) {
      setError(err.message || 'Could not register application.');
    } finally {
      setSubmitting(false);
    }
  };

  const previewOrigin =
    typeof window !== 'undefined' ? window.location.origin : 'https://picare.app';

  return (
    <form onSubmit={handleSubmit} className="ui-card p-6 sm:p-7 space-y-5">
      <div className="space-y-1">
        <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700">
          Step 3 · Application Setup
        </span>
        <h3 className="text-lg font-bold text-slate-900">Register Pi Application</h3>
        <p className="text-sm text-slate-600">
          Configure your app details to generate a private Developer Dashboard and public Reporting
          Portal link.
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="app-name" className="block text-xs font-semibold text-slate-700">
            Application Name
          </label>
          <input
            id="app-name"
            type="text"
            required
            minLength={2}
            maxLength={150}
            placeholder="PiMart Checkout"
            value={name}
            onChange={(e) => handleNameChange(e.target.value)}
            className="ui-input mt-1.5"
          />
        </div>

        <div>
          <label htmlFor="app-slug" className="block text-xs font-semibold text-slate-700">
            Reporting URL Slug
          </label>
          <input
            id="app-slug"
            type="text"
            required
            minLength={2}
            maxLength={100}
            pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$"
            placeholder="pimart-checkout"
            value={reportingSlug}
            onChange={(e) => {
              setSlugEdited(true);
              setReportingSlug(e.target.value.toLowerCase());
            }}
            className="ui-input mt-1.5 font-mono"
          />
        </div>
      </div>

      <div className="rounded-xl bg-slate-50 border border-slate-200/80 px-4 py-3 text-xs">
        <span className="font-semibold text-slate-600">Live Reporting Link Preview: </span>
        <code className="font-mono text-brand-700 break-all">
          {previewOrigin}/report/{reportingSlug || 'your-app-slug'}
        </code>
      </div>

      <div>
        <label htmlFor="app-description" className="block text-xs font-semibold text-slate-700">
          Short Description (shown to Pioneers on Reporting Portal)
        </label>
        <input
          id="app-description"
          type="text"
          maxLength={2000}
          placeholder="Marketplace app for Pioneers"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="ui-input mt-1.5"
        />
      </div>

      <div>
        <label htmlFor="app-url" className="block text-xs font-semibold text-slate-700">
          Pi App / PiNet URL (optional)
        </label>
        <input
          id="app-url"
          type="url"
          maxLength={500}
          placeholder="https://pimart.pinet.com"
          value={piAppUrl}
          onChange={(e) => setPiAppUrl(e.target.value)}
          className="ui-input mt-1.5"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        {onBack ? (
          <button type="button" onClick={onBack} className="ui-btn-secondary">
            ← Back to Organization
          </button>
        ) : (
          <span />
        )}
        <button type="submit" disabled={submitting} className="ui-btn-primary">
          <span>{submitting ? 'Generating Link...' : 'Generate Reporting Link'}</span>
          <span aria-hidden="true">→</span>
        </button>
      </div>
    </form>
  );
}
