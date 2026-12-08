import { useState } from 'react';
import { createOrganization } from '../../api/tenancyApi';
import { ErrorBanner } from '../../components/EmptyState';

function slugify(value) {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

export default function OrgSetupForm({ onCreated, onCancel = null }) {
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [slugEdited, setSlugEdited] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleNameChange = (value) => {
    setName(value);
    if (!slugEdited) {
      setSlug(slugify(value));
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const org = await createOrganization({
        name: name.trim(),
        slug: slug.trim(),
      });
      setName('');
      setSlug('');
      setSlugEdited(false);
      onCreated?.(org);
    } catch (err) {
      setError(err.message || 'Could not create organization.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="ui-card p-6 sm:p-7 space-y-5">
      <div className="space-y-1">
        <span className="inline-flex items-center rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-semibold text-brand-700">
          Step 2 · Organization Workspace
        </span>
        <h2 className="text-lg font-bold text-slate-900">Create Your Organization</h2>
        <p className="text-sm text-slate-600">
          Organizations group your Pi apps and team members under isolated permissions.
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="org-name" className="block text-xs font-semibold text-slate-700">
            Organization Name
          </label>
          <input
            id="org-name"
            type="text"
            required
            minLength={2}
            maxLength={150}
            placeholder="PiPay Labs"
            value={name}
            onChange={(e) => handleNameChange(e.target.value)}
            className="ui-input mt-1.5"
          />
          <p className="mt-1 text-[11px] text-slate-500">Your company, studio, or Pi team name.</p>
        </div>

        <div>
          <label htmlFor="org-slug" className="block text-xs font-semibold text-slate-700">
            Organization Slug
          </label>
          <input
            id="org-slug"
            type="text"
            required
            minLength={2}
            maxLength={100}
            pattern="^[a-z0-9]+(?:-[a-z0-9]+)*$"
            placeholder="pipay-labs"
            value={slug}
            onChange={(e) => {
              setSlugEdited(true);
              setSlug(e.target.value.toLowerCase());
            }}
            className="ui-input mt-1.5 font-mono"
          />
          <p className="mt-1 text-[11px] text-slate-500">Lowercase letters, numbers, hyphens.</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        {onCancel ? (
          <button type="button" onClick={onCancel} className="ui-btn-secondary">
            Cancel
          </button>
        ) : (
          <span />
        )}
        <button type="submit" disabled={submitting} className="ui-btn-primary">
          <span>{submitting ? 'Creating Organization...' : 'Create Organization & Continue'}</span>
          <span aria-hidden="true">→</span>
        </button>
      </div>
    </form>
  );
}
