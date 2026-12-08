import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('Pi Ecosystem Reliability Directory', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    delete window.Pi;
  });

  it('renders public app cards, resolution rate, leaderboard, and Priority Boost payment', async () => {
    window.Pi = {
      init: vi.fn(),
      authenticate: vi.fn(),
      createPayment: vi.fn(async (_data, callbacks) => {
        await callbacks.onReadyForServerApproval('pi_boost_123');
        await callbacks.onReadyForServerCompletion('pi_boost_123', 'tx_boost_abc');
      }),
    };

    vi.stubGlobal(
      'fetch',
      vi.fn(async (url, options = {}) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              user: { id: 'u1', pi_uid: 'pi_1', pi_username: 'pioneer_joe' },
              organizations: [],
            }),
          };
        }
        if (target.endsWith('/portal/directory')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              summary: { active_apps: 1, total_reports: 4, total_resolved_incidents: 3 },
              apps: [
                {
                  id: 'app_1',
                  name: 'PiMart Checkout',
                  description: 'Peer-to-peer marketplace',
                  reporting_slug: 'pimart-checkout',
                  pi_app_url: 'https://pimart.pinet.com',
                  plan: 'pro',
                  health_status: 'degraded',
                  total_reports: 4,
                  open_incidents: 1,
                  resolved_incidents: 3,
                  resolution_rate_pct: 75,
                },
              ],
              top_bug_hunters: [
                {
                  pi_username: 'bug_hunter_99',
                  total_reports: 4,
                  resolved_reports: 3,
                  points: 38,
                  rank_badge: 'Gold Guardian',
                },
              ],
              live_pulse: [
                {
                  incident_id: 'inc_live_1',
                  application_name: 'PiMart Checkout',
                  reporting_slug: 'pimart-checkout',
                  title: 'Payment approval hang fixed',
                  category: 'payment',
                  severity: 'high',
                  status: 'resolved',
                  estimated_affected_users: 7,
                  updated_at: '2026-12-08T10:00:00Z',
                },
              ],
            }),
          };
        }
        if (target.endsWith('/payments/approve') && options.method === 'POST') {
          return { ok: true, status: 200, json: async () => ({ id: 'p1', status: 'approved' }) };
        }
        if (target.endsWith('/payments/complete') && options.method === 'POST') {
          return {
            ok: true,
            status: 200,
            json: async () => ({ id: 'p1', status: 'completed', txid: 'tx_boost_abc' }),
          };
        }
        if (target.endsWith('/portal/nominate') && options.method === 'POST') {
          return {
            ok: true,
            status: 201,
            json: async () => ({
              id: 'app_nom_1',
              name: 'PiMap Explorer',
              reporting_slug: 'pimap-explorer',
              is_claimed: false,
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/directory']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /pi app reliability directory/i }),
    ).toBeInTheDocument();
    expect(screen.getAllByText('PiMart Checkout').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('75%')).toBeInTheDocument();

    // Switch to Live Pulse & Insights tab
    fireEvent.click(screen.getByRole('tab', { name: /live pulse & insights/i }));
    expect(await screen.findByText('Payment approval hang fixed')).toBeInTheDocument();

    // Switch to Bug Hunter Leaderboard tab
    fireEvent.click(screen.getByRole('tab', { name: /bug hunter leaderboard/i }));
    expect(await screen.findByText('@bug_hunter_99')).toBeInTheDocument();
    expect(screen.getAllByText('Gold Guardian').length).toBeGreaterThanOrEqual(1);

    // Return to Apps Directory tab to boost & nominate
    fireEvent.click(screen.getByRole('tab', { name: /apps directory/i }));
    fireEvent.click(screen.getByRole('button', { name: /boost \(1 π\)/i }));

    await waitFor(() => {
      expect(screen.getByText(/sent 1 π priority boost to pimart checkout/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /\+ nominate any pi app/i }));
    fireEvent.change(screen.getByLabelText(/pi app name/i), {
      target: { value: 'PiMap Explorer' },
    });
    fireEvent.click(screen.getByRole('button', { name: /add unclaimed pi app/i }));

    await waitFor(() => {
      expect(screen.getByText(/pimap explorer/i)).toBeInTheDocument();
      expect(screen.getByRole('link', { name: /open live pulse & report/i })).toHaveAttribute(
        'href',
        '/report/pimap-explorer',
      );
    });
  });
});
