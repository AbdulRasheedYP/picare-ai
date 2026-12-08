import { apiRequest } from './client';

export function loginWithPi(accessToken) {
  return apiRequest('/auth/pi', {
    method: 'POST',
    body: JSON.stringify({ access_token: accessToken }),
  });
}

export function loginDevMock(piUid, piUsername) {
  return apiRequest('/auth/dev-mock', {
    method: 'POST',
    body: JSON.stringify({ pi_uid: piUid, pi_username: piUsername }),
  });
}

export function fetchMe() {
  return apiRequest('/auth/me');
}

export function logout() {
  return apiRequest('/auth/logout', { method: 'POST' });
}
