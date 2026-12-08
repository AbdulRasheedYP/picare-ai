import { apiRequest } from './client';

export function getPaymentPlans() {
  return apiRequest('/payments/plans');
}

export function approvePiPayment(payload) {
  return apiRequest('/payments/approve', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function completePiPayment(payload) {
  return apiRequest('/payments/complete', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function simulateDevPayment(payload) {
  return apiRequest('/payments/dev-simulate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function listPaymentHistory() {
  return apiRequest('/payments/history');
}
