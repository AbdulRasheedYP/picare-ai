import { apiRequest } from './client';
import { resolveApiAssetUrl } from './reportingApi';

export function getAppDashboard(appId) {
  return apiRequest(`/apps/${encodeURIComponent(appId)}/dashboard`);
}

export function listAppIncidents(
  appId,
  {
    status = '',
    severity = '',
    category = '',
    needsReview = false,
    q = '',
    sort = 'created_at',
    page = 1,
    pageSize = 20,
  } = {},
) {
  const params = new URLSearchParams({
    sort,
    page: String(page),
    page_size: String(pageSize),
  });
  if (status) {
    params.set('status', status);
  }
  if (severity) {
    params.set('severity', severity);
  }
  if (category) {
    params.set('category', category);
  }
  if (needsReview) {
    params.set('needs_review', 'true');
  }
  if (q && q.trim()) {
    params.set('q', q.trim());
  }
  return apiRequest(`/apps/${encodeURIComponent(appId)}/incidents?${params.toString()}`);
}

export function getIncidentDetail(appId, incidentId) {
  return apiRequest(
    `/apps/${encodeURIComponent(appId)}/incidents/${encodeURIComponent(incidentId)}`,
  );
}

export function updateIncident(appId, incidentId, payload) {
  return apiRequest(
    `/apps/${encodeURIComponent(appId)}/incidents/${encodeURIComponent(incidentId)}`,
    {
      method: 'PATCH',
      body: JSON.stringify(payload),
    },
  );
}

export function addIncidentNote(appId, incidentId, payload) {
  return apiRequest(
    `/apps/${encodeURIComponent(appId)}/incidents/${encodeURIComponent(incidentId)}/notes`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}

export function resolveDuplicateDecision(appId, reportId, payload) {
  return apiRequest(
    `/apps/${encodeURIComponent(appId)}/reports/${encodeURIComponent(reportId)}/duplicate-decision`,
    {
      method: 'POST',
      body: JSON.stringify(payload),
    },
  );
}

export function getDashboardAttachmentUrl(relativePath) {
  return resolveApiAssetUrl(relativePath);
}
