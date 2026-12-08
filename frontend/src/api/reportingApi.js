import { apiRequest } from './client';

const API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1').replace(
  /\/api\/v1\/?$/,
  '',
);

export function getPortalDirectory() {
  return apiRequest('/portal/directory');
}

export function nominateCommunityApp(payload) {
  return apiRequest('/portal/nominate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function getPortalApp(reportingSlug) {
  return apiRequest(`/portal/${encodeURIComponent(reportingSlug)}`);
}

export function getPortalPulse(reportingSlug) {
  return apiRequest(`/portal/${encodeURIComponent(reportingSlug)}/pulse`);
}

export function voteIncidentMeToo(reportingSlug, incidentId) {
  return apiRequest(
    `/portal/${encodeURIComponent(reportingSlug)}/incidents/${encodeURIComponent(incidentId)}/me-too`,
    { method: 'POST' },
  );
}

export function submitPortalReport(reportingSlug, formData) {
  return apiRequest(`/portal/${encodeURIComponent(reportingSlug)}/reports`, {
    method: 'POST',
    body: formData,
  });
}

export function listMyReports({ page = 1, pageSize = 20, status = '' } = {}) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  if (status) {
    params.set('status', status);
  }
  return apiRequest(`/reports/my?${params.toString()}`);
}

export function getTrackedReport(trackingRef) {
  return apiRequest(`/reports/track/${encodeURIComponent(trackingRef)}`);
}

export function addReportFollowup(trackingRef, payload) {
  return apiRequest(`/reports/track/${encodeURIComponent(trackingRef)}/followups`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function resolveApiAssetUrl(relativePath) {
  if (!relativePath) {
    return '';
  }
  if (relativePath.startsWith('http://') || relativePath.startsWith('https://')) {
    return relativePath;
  }
  return `${API_ORIGIN}${relativePath}`;
}
