import { apiRequest } from './client';

export function createOrganization(payload) {
  return apiRequest('/orgs', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listOrganizations() {
  return apiRequest('/orgs');
}

export function listOrgMembers(orgId) {
  return apiRequest(`/orgs/${orgId}/members`);
}

export function inviteOrgMember(orgId, payload) {
  return apiRequest(`/orgs/${orgId}/members`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function updateMemberRole(orgId, memberId, role) {
  return apiRequest(`/orgs/${orgId}/members/${memberId}`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
  });
}

export function createApplication(orgId, payload) {
  return apiRequest(`/orgs/${orgId}/apps`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listOrgApplications(orgId) {
  return apiRequest(`/orgs/${orgId}/apps`);
}

export function getApplication(appId) {
  return apiRequest(`/apps/${appId}`);
}

export function updateApplication(appId, payload) {
  return apiRequest(`/apps/${appId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export function claimCommunityApp(appId, organizationId) {
  return apiRequest(`/apps/${appId}/claim`, {
    method: 'POST',
    body: JSON.stringify({ organization_id: organizationId }),
  });
}
