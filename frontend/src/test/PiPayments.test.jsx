import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('Pi Payments & Pro Plan Upgrade Flow', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    delete window.Pi;
  });

  it('executes official Pi.createPayment approval and completion callbacks', async () => {
    let orgPlan = 'free';
    const receipts = [];

    window.Pi = {
      init: vi.fn(),
      authenticate: vi.fn(),
      createPayment: vi.fn(async (_paymentData, callbacks) => {
        await callbacks.onReadyForServerApproval('pi_pay_sdk_999');
        await callbacks.onReadyForServerCompletion('pi_pay_sdk_999', 'tx_mainnet_abc123');
      }),
    };

    const fetchMock = vi.fn(async (url, options = {}) => {
      const target = String(url);
      if (target.endsWith('/auth/me')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            user: { id: 'u1', pi_uid: 'pi_1', pi_username: 'alice_pi' },
            organizations: [
              {
                organization_id: 'org_1',
                name: 'PiPay Labs',
                slug: 'pipay-labs',
                role: 'owner',
                plan: orgPlan,
              },
            ],
          }),
        };
      }
      if (target.endsWith('/apps/app_1')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            id: 'app_1',
            organization_id: 'org_1',
            name: 'PiMart Checkout',
            description: 'Marketplace',
            app_identifier: 'app_9f8c7d12',
            reporting_slug: 'pimart-checkout',
            reporting_url: 'https://picare.example.com/report/pimart-checkout',
            is_active: true,
            settings: {},
          }),
        };
      }
      if (target.endsWith('/orgs/org_1/members')) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (target.endsWith('/payments/history')) {
        return { ok: true, status: 200, json: async () => receipts };
      }
      if (target.endsWith('/payments/approve') && options.method === 'POST') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            id: 'pay_row_1',
            pi_payment_id: 'pi_pay_sdk_999',
            payer_user_id: 'u1',
            organization_id: 'org_1',
            application_id: null,
            payment_type: 'org_pro_upgrade',
            amount_pi: '5.0',
            memo: 'Upgrade',
            status: 'approved',
            txid: null,
            created_at: '2026-12-08T10:00:00Z',
            updated_at: '2026-12-08T10:00:00Z',
          }),
        };
      }
      if (target.endsWith('/payments/complete') && options.method === 'POST') {
        orgPlan = 'pro';
        const completed = {
          id: 'pay_row_1',
          pi_payment_id: 'pi_pay_sdk_999',
          payer_user_id: 'u1',
          organization_id: 'org_1',
          application_id: null,
          payment_type: 'org_pro_upgrade',
          amount_pi: '5.0',
          memo: 'PiCare Pro Workspace',
          status: 'completed',
          txid: 'tx_mainnet_abc123',
          created_at: '2026-12-08T10:00:00Z',
          updated_at: '2026-12-08T10:01:00Z',
        };
        receipts.push(completed);
        return { ok: true, status: 200, json: async () => completed };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal('fetch', fetchMock);

    render(
      <MemoryRouter initialEntries={['/apps/app_1/settings']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/starter free/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /upgrade to pro \(5 pi\)/i }));

    await waitFor(() => {
      expect(screen.getByText(/payment verified on pi blockchain/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/pro active/i)).toBeInTheDocument();
    expect(screen.getByText('tx_mainnet_abc123')).toBeInTheDocument();
    expect(window.Pi.createPayment).toHaveBeenCalledTimes(1);
  });
});
