import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('Reporting Portal & Customer Tracking Flows', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('submits an issue on /report/:slug and displays the tracking reference', async () => {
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
        if (target.endsWith('/portal/pimart')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              application_id: 'app_1',
              name: 'PiMart Checkout',
              description: 'Marketplace checkout portal',
              reporting_slug: 'pimart',
              is_active: true,
              allowed_categories: ['payment', 'auth', 'ui_ux'],
            }),
          };
        }
        if (target.endsWith('/portal/pimart/pulse')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              application_id: 'app_1',
              application_name: 'PiMart Checkout',
              description: 'Marketplace checkout portal',
              reporting_slug: 'pimart',
              health_status: 'degraded',
              open_incidents_count: 1,
              resolved_incidents_count: 0,
              resolution_rate_pct: 0,
              incidents: [
                {
                  id: 'inc_1',
                  title: 'Known Checkout Timeout',
                  category: 'payment',
                  severity: 'high',
                  status: 'under_review',
                  report_count: 2,
                  estimated_affected_users: 4,
                  updated_at: '2026-12-08T10:00:00Z',
                  viewer_has_voted: false,
                },
              ],
            }),
          };
        }
        if (target.endsWith('/portal/pimart/incidents/inc_1/me-too') && options.method === 'POST') {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              incident_id: 'inc_1',
              estimated_affected_users: 5,
              already_voted: false,
            }),
          };
        }
        if (target.endsWith('/portal/pimart/reports') && options.method === 'POST') {
          return {
            ok: true,
            status: 201,
            json: async () => ({
              id: 'rep_1',
              tracking_ref: 'PIC-2026-000042',
              status: 'reported',
              ai_status: 'pending',
              created_at: '2026-12-08T10:00:00Z',
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/report/pimart']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: 'PiMart Checkout' })).toBeInTheDocument();
    expect(await screen.findByText('Known Checkout Timeout')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /me too \(\+1\)/i }));
    await waitFor(() => {
      expect(screen.getByText(/✓ confirmed \(\+1\)/i)).toBeInTheDocument();
      expect(screen.getByText(/5 pioneer\(s\) affected/i)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText(/short summary of the problem/i), {
      target: { value: 'Checkout spins forever' },
    });
    fireEvent.change(screen.getByLabelText(/describe what went wrong/i), {
      target: { value: 'Spinner never finishes after approving payment in Pi Browser.' },
    });
    fireEvent.click(screen.getByRole('button', { name: /submit issue report/i }));

    await waitFor(() => {
      expect(screen.getByText('PIC-2026-000042')).toBeInTheDocument();
    });
    expect(screen.getByRole('link', { name: /track report progress/i })).toHaveAttribute(
      'href',
      '/track/PIC-2026-000042',
    );
  });

  it('shows empty state on /my-reports when pioneer has no reports', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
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
        if (target.includes('/reports/my')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              items: [],
              pagination: { page: 1, page_size: 20, total_items: 0, total_pages: 1 },
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/my-reports']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/no reports found/i)).toBeInTheDocument();
  });

  it('renders resolved report on /track/:ref and allows confirming resolution', async () => {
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
        if (target.endsWith('/reports/track/PIC-2026-000042')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              tracking_ref: 'PIC-2026-000042',
              application_name: 'PiMart Checkout',
              title: 'Checkout spins forever',
              description: 'Spinner never finishes after approving payment.',
              category: 'payment',
              steps_to_reproduce: null,
              status: 'resolved',
              ai_status: 'completed',
              incident_summary: {
                status: 'resolved',
                severity: 'critical',
                resolution_notes: 'Fixed idempotency check in payment callback.',
              },
              attachments: [],
              followups: [],
              created_at: '2026-12-08T10:00:00Z',
              updated_at: '2026-12-08T11:00:00Z',
            }),
          };
        }
        if (
          target.endsWith('/reports/track/PIC-2026-000042/followups') &&
          options.method === 'POST'
        ) {
          return {
            ok: true,
            status: 201,
            json: async () => ({
              id: 'fu_1',
              author_role: 'reporter',
              message: 'Works great now!',
              created_at: '2026-12-08T11:05:00Z',
            }),
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/track/PIC-2026-000042']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByText('Fixed idempotency check in payment callback.'),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/add additional details or reply/i), {
      target: { value: 'Works great now!' },
    });
    fireEvent.click(screen.getByLabelText(/confirm that this issue is resolved for me/i));
    fireEvent.click(screen.getByRole('button', { name: /send update/i }));

    expect(await screen.findByText('Works great now!')).toBeInTheDocument();
  });
});
