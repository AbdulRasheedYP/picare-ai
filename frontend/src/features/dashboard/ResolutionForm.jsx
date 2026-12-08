import { useEffect, useState } from 'react';
import { addIncidentNote, updateIncident } from '../../api/dashboardApi';

const STATUS_OPTIONS = [
  'reported',
  'analysing',
  'under_review',
  'in_progress',
  'resolved',
  'verified',
  'closed',
];

const SEVERITY_OPTIONS = ['critical', 'high', 'medium', 'low'];

export default function ResolutionForm({ appId, incident, canWrite = false, onUpdated }) {
  const [status, setStatus] = useState(incident.status);
  const [severity, setSeverity] = useState(incident.severity);
  const [actualCause, setActualCause] = useState(incident.actual_cause || '');
  const [resolutionNotes, setResolutionNotes] = useState(incident.resolution_notes || '');
  const [notifyReporters, setNotifyReporters] = useState(false);
  const [saving, setSaving] = useState(false);
  const [noteMessage, setNoteMessage] = useState('');
  const [notePublic, setNotePublic] = useState(true);
  const [sendingNote, setSendingNote] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    setStatus(incident.status);
    setSeverity(incident.severity);
    setActualCause(incident.actual_cause || '');
    setResolutionNotes(incident.resolution_notes || '');
  }, [incident]);

  const handleSaveResolution = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setFeedback(null);
    try {
      await updateIncident(appId, incident.id, {
        status,
        severity,
        actual_cause: actualCause.trim() || null,
        resolution_notes: resolutionNotes.trim() || null,
        notify_reporters: notifyReporters,
      });
      setFeedback('Incident resolution details saved.');
      setNotifyReporters(false);
      await onUpdated?.();
    } catch (err) {
      setError(err.message || 'Unable to update incident.');
    } finally {
      setSaving(false);
    }
  };

  const handleAddNote = async (event) => {
    event.preventDefault();
    if (!noteMessage.trim()) {
      return;
    }
    setSendingNote(true);
    setError(null);
    setFeedback(null);
    try {
      const res = await addIncidentNote(appId, incident.id, {
        message: noteMessage.trim(),
        is_public: notePublic,
      });
      setNoteMessage('');
      setFeedback(
        res.is_public
          ? `Public update sent to ${res.reports_updated} report(s).`
          : 'Internal developer note saved.',
      );
      await onUpdated?.();
    } catch (err) {
      setError(err.message || 'Failed to add note.');
    } finally {
      setSendingNote(false);
    }
  };

  return (
    <div className="space-y-4">
      {!canWrite && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
          You have read-only viewer access for this application. Contact an owner/admin to edit
          incident status or notes.
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700"
        >
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
          {feedback}
        </div>
      )}

      <form
        onSubmit={handleSaveResolution}
        className="rounded-xl border border-slate-200 bg-white p-5 space-y-4 shadow-sm"
      >
        <h3 className="text-base font-semibold text-slate-900">Resolution & Triage</h3>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label htmlFor="res-status" className="block text-xs font-medium text-slate-700">
              Incident Status
            </label>
            <select
              id="res-status"
              disabled={!canWrite}
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm bg-white disabled:bg-slate-100"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt.replace('_', ' ')}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="res-severity" className="block text-xs font-medium text-slate-700">
              Severity {incident.severity_overridden ? '(Overridden)' : ''}
            </label>
            <select
              id="res-severity"
              disabled={!canWrite}
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="mt-1 w-full min-h-[44px] rounded-lg border border-slate-300 px-3 text-sm bg-white disabled:bg-slate-100"
            >
              {SEVERITY_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label htmlFor="res-cause" className="block text-xs font-medium text-slate-700">
            Actual Root Cause
          </label>
          <textarea
            id="res-cause"
            rows={2}
            disabled={!canWrite}
            value={actualCause}
            onChange={(e) => setActualCause(e.target.value)}
            placeholder="Document verified root cause after investigation..."
            className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm disabled:bg-slate-100"
          />
        </div>

        <div>
          <label htmlFor="res-notes" className="block text-xs font-medium text-slate-700">
            Resolution Notes
          </label>
          <textarea
            id="res-notes"
            rows={2}
            disabled={!canWrite}
            value={resolutionNotes}
            onChange={(e) => setResolutionNotes(e.target.value)}
            placeholder="Describe fix deployed or customer instructions..."
            className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm disabled:bg-slate-100"
          />
        </div>

        {canWrite && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 min-h-[44px] text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={notifyReporters}
                onChange={(e) => setNotifyReporters(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              <span>Publish resolution notes to affected Pioneers</span>
            </label>

            <button
              type="submit"
              disabled={saving}
              className="min-h-[44px] px-5 rounded-lg bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save Resolution'}
            </button>
          </div>
        )}
      </form>

      {canWrite && (
        <form
          onSubmit={handleAddNote}
          className="rounded-xl border border-slate-200 bg-white p-5 space-y-3 shadow-sm"
        >
          <h3 className="text-sm font-semibold text-slate-900">Post Update or Internal Note</h3>
          <textarea
            aria-label="Developer update message"
            rows={2}
            required
            value={noteMessage}
            onChange={(e) => setNoteMessage(e.target.value)}
            placeholder="Write a customer status update or internal engineering note..."
            className="w-full rounded-lg border border-slate-300 p-3 text-sm"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="inline-flex items-center gap-2 min-h-[44px] text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={notePublic}
                onChange={(e) => setNotePublic(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-brand-600"
              />
              <span>Visible to customer on tracking page</span>
            </label>
            <button
              type="submit"
              disabled={sendingNote}
              className="min-h-[44px] px-4 rounded-lg bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800 disabled:opacity-50"
            >
              {sendingNote
                ? 'Posting...'
                : notePublic
                  ? 'Send Public Update'
                  : 'Save Internal Note'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
