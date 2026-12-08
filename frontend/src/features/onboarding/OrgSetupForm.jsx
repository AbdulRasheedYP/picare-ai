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

export default function OrgSetupForm({ onCreated }) {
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
    <form
      onSubmit={handleSubmit}
      className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm"
    >
      <div>
        <h2 className="text-base font-semibold text-slate-900">Create Organization</h2>
        <p className="text-xs text-slate-600 mt-0.5">
          Register your team or business to manage Pi applications.
        </p>
      </div>

      <ErrorBanner message={error} />

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="org-name" className="block text-xs font-medium text-slate-700">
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
            className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm"
          />
        </div>

        <div>
          <label htmlFor="org-slug" className="block text-xs font-medium text-slate-700">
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
            className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm font-mono"
          />
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
      >
        {submitting ? 'Creating...' : 'Create Organization'}
      </button>
    </form>
  );
}
