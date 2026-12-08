import { useState } from 'react';
import { submitPortalReport } from '../../api/reportingApi';
import { ErrorBanner } from '../../components/EmptyState';

const CATEGORY_LABELS = {
  crash: 'App Crash / Freeze',
  payment: 'Pi Payment Issue',
  auth: 'Login / Pi Account',
  performance: 'Slow Loading',
  ui_ux: 'Screen / Display Issue',
  integration: 'Connection / Integration',
  other: 'Other Problem',
};

const MAX_FILES = 3;
const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ALLOWED_TYPES = new Set(['image/png', 'image/jpeg', 'image/webp']);

export default function ReportForm({ portalApp, onSubmitted }) {
  const categories = portalApp.allowed_categories?.length
    ? portalApp.allowed_categories
    : ['payment', 'auth', 'crash', 'ui_ux', 'other'];

  const [category, setCategory] = useState(categories[0]);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [stepsToReproduce, setStepsToReproduce] = useState('');
  const [files, setFiles] = useState([]);
  const [deviceConsented, setDeviceConsented] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const handleFileChange = (event) => {
    setError(null);
    const selected = Array.from(event.target.files || []);
    const merged = [...files, ...selected];
    if (merged.length > MAX_FILES) {
      setError(`You can attach up to ${MAX_FILES} screenshots.`);
      event.target.value = '';
      return;
    }
    for (const file of selected) {
      if (!ALLOWED_TYPES.has(file.type)) {
        setError('Only PNG, JPEG, and WebP screenshots are supported.');
        event.target.value = '';
        return;
      }
      if (file.size > MAX_FILE_BYTES) {
        setError(`"${file.name}" exceeds the 5 MB limit.`);
        event.target.value = '';
        return;
      }
    }
    setFiles(merged);
    event.target.value = '';
  };

  const removeFile = (index) => {
    setFiles((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append('title', title.trim());
      formData.append('description', description.trim());
      formData.append('category', category);
      if (stepsToReproduce.trim()) {
        formData.append('steps_to_reproduce', stepsToReproduce.trim());
      }
      formData.append('device_info_consented', String(deviceConsented));
      if (deviceConsented) {
        formData.append(
          'device_browser_info',
          JSON.stringify({
            userAgent: navigator.userAgent,
            viewport: `${window.innerWidth}x${window.innerHeight}`,
          }),
        );
      }
      for (const file of files) {
        formData.append('screenshots', file);
      }

      const created = await submitPortalReport(portalApp.reporting_slug, formData);
      onSubmitted?.(created);
    } catch (err) {
      setError(err.message || 'Could not submit your report. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="ui-card p-6 sm:p-7 space-y-6">
      <ErrorBanner message={error} />

      <div className="space-y-2.5">
        <span className="block text-xs font-semibold uppercase tracking-wide text-slate-500">
          What kind of problem is it?
        </span>
        <div className="grid grid-cols-2 sm:flex sm:flex-wrap gap-2">
          {categories.map((cat) => {
            const active = category === cat;
            return (
              <button
                key={cat}
                type="button"
                onClick={() => setCategory(cat)}
                className={`min-h-[44px] px-3 sm:px-4 rounded-xl text-xs font-semibold border text-center transition ${
                  active
                    ? 'bg-brand-600 text-white border-brand-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:border-slate-300 hover:bg-slate-50'
                }`}
              >
                {CATEGORY_LABELS[cat] || cat}
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <label htmlFor="report-title" className="block text-sm font-semibold text-slate-800">
          Short summary of the problem
        </label>
        <input
          id="report-title"
          type="text"
          required
          minLength={5}
          maxLength={200}
          placeholder="e.g., Payment screen stalls"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className="ui-input mt-1.5"
        />
      </div>

      <div>
        <label htmlFor="report-description" className="block text-sm font-semibold text-slate-800">
          Describe what went wrong
        </label>
        <textarea
          id="report-description"
          rows={4}
          required
          minLength={15}
          maxLength={5000}
          placeholder="Tell us what happened, any error message you saw, and what you expected..."
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white p-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
        />
      </div>

      <div>
        <label htmlFor="report-steps" className="block text-sm font-semibold text-slate-800">
          Steps to reproduce (optional)
        </label>
        <textarea
          id="report-steps"
          rows={3}
          maxLength={3000}
          placeholder="1. Open Cart  2. Tap Pay with Pi  3. Loading never finishes"
          value={stepsToReproduce}
          onChange={(e) => setStepsToReproduce(e.target.value)}
          className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white p-3.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
        />
      </div>

      <div className="space-y-2 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-4">
        <label htmlFor="report-screenshots" className="block text-sm font-semibold text-slate-800">
          Add screenshots (optional, up to 3 images, max 5 MB each)
        </label>
        <input
          id="report-screenshots"
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple
          onChange={handleFileChange}
          className="block w-full text-sm text-slate-600 file:mr-3 file:min-h-[44px] file:rounded-xl file:border file:border-slate-300 file:bg-white file:px-4 file:text-xs file:font-semibold file:text-slate-700 hover:file:bg-slate-100"
        />

        {files.length > 0 && (
          <ul className="space-y-2 pt-2">
            {files.map((file, idx) => (
              <li
                key={`${file.name}-${idx}`}
                className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs"
              >
                <span className="truncate font-medium text-slate-700">
                  {file.name} ({Math.max(1, Math.round(file.size / 1024))} KB)
                </span>
                <button
                  type="button"
                  onClick={() => removeFile(idx)}
                  className="min-h-[44px] px-2 text-red-600 font-semibold hover:underline"
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <label className="flex items-start gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700 cursor-pointer">
        <input
          type="checkbox"
          checked={deviceConsented}
          onChange={(e) => setDeviceConsented(e.target.checked)}
          className="mt-0.5 h-5 w-5 rounded border-slate-300 text-brand-600"
        />
        <span>
          Include basic browser and screen size info to help the developer reproduce this issue
          (optional).
        </span>
      </label>

      <button type="submit" disabled={submitting} className="ui-btn-primary w-full sm:w-auto px-6">
        {submitting ? 'Submitting report...' : 'Submit Issue Report'}
      </button>
    </form>
  );
}
