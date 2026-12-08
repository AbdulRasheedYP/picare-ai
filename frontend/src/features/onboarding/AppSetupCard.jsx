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
    <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-slate-900">{app.name}</h3>
          <p className="text-xs font-mono text-slate-500 mt-0.5">{app.app_identifier}</p>
        </div>
        <span
          className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${
            app.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-600'
          }`}
        >
          {app.is_active ? 'Active' : 'Paused'}
        </span>
      </div>

      {app.description && <p className="text-sm text-slate-600">{app.description}</p>}

      <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 space-y-2">
        <p className="text-xs font-medium text-slate-700">Customer Reporting Portal Link</p>
        <div className="flex flex-wrap items-center gap-2">
          <code className="flex-1 min-w-0 truncate text-xs text-slate-800">
            {app.reporting_url}
          </code>
          <button
            type="button"
            onClick={handleCopy}
            className="min-h-[44px] px-3 rounded-lg border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-100"
          >
            {copied ? 'Copied!' : 'Copy Link'}
          </button>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 pt-1">
        <Link
          to={`/apps/${app.id}/dashboard`}
          className="inline-flex items-center min-h-[44px] px-4 rounded-lg bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700"
        >
          Open Dashboard
        </Link>
        <Link
          to={`/apps/${app.id}/settings`}
          className="inline-flex items-center min-h-[44px] px-4 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          App Settings & Team
        </Link>
        <Link
          to={`/report/${app.reporting_slug}`}
          className="inline-flex items-center min-h-[44px] px-4 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
        >
          Preview Portal
        </Link>
      </div>
    </div>
  );
}

export default function AppSetupCard({ organizationId, onCreated }) {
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

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm"
    >
      <div>
        <h3 className="text-base font-semibold text-slate-900">Register Pi Application</h3>
        <p className="text-xs text-slate-600 mt-0.5">
          Generates an isolated dashboard and unique Reporting Portal link.
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="app-name" className="block text-xs font-medium text-slate-700">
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
            className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
          />
        </div>

        <div>
          <label htmlFor="app-slug" className="block text-xs font-medium text-slate-700">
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
            className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm font-mono"
          />
        </div>
      </div>

      <div>
        <label htmlFor="app-description" className="block text-xs font-medium text-slate-700">
          Short Description
        </label>
        <input
          id="app-description"
          type="text"
          maxLength={2000}
          placeholder="Marketplace app for Pioneers"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
        />
      </div>

      <div>
        <label htmlFor="app-url" className="block text-xs font-medium text-slate-700">
          Pi App / PiNet URL (optional)
        </label>
        <input
          id="app-url"
          type="url"
          maxLength={500}
          placeholder="https://pimart.pinet.com"
          value={piAppUrl}
          onChange={(e) => setPiAppUrl(e.target.value)}
          className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
        />
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
      >
        {submitting ? 'Registering...' : 'Generate Reporting Link'}
      </button>
    </form>
  );
}
