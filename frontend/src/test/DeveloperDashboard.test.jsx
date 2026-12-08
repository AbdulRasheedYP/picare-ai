import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

const APP_1 = {
  id: 'app_1',
  organization_id: 'org_1',
  name: 'PiMart Wallet',
  app_identifier: 'pimart-wallet',
  reporting_slug: 'pimart-wallet',
  is_active: true,
};

const DASHBOARD_PAYLOAD = {
  application_id: 'app_1',
  metrics: {
    total_reports: 4,
    open_incidents: 2,
    critical_high_incidents: 1,
    recurring_incidents: 1,
    needs_duplicate_review: 1,
    total_estimated_affected_users: 12,
  },
  by_category: { payment: 3, ui_ux: 1 },
  recent_incidents: [],
};

const INCIDENT_1 = {
  id: 'inc_1',
  application_id: 'app_1',
  title: 'Checkout payment callback hangs',
  summary: 'Approval spinner stalls on Pi Browser.',
  category: 'payment',
  severity: 'critical',
  severity_overridden: false,
  status: 'under_review',
  report_count: 3,
  estimated_affected_users: 10,
  needs_duplicate_review: true,
  assigned_to_user_id: null,
  actual_cause: null,
  resolution_notes: null,
  resolved_at: null,
  created_at: '2026-12-08T10:00:00Z',
  updated_at: '2026-12-08T11:00:00Z',
};

const INCIDENT_2 = {
  ...INCIDENT_1,
  id: 'inc_2',
  title: 'Dark mode footer alignment',
  summary: 'Footer wraps on mobile.',
  category: 'ui_ux',
  severity: 'low',
  report_count: 1,
  estimated_affected_users: 2,
  needs_duplicate_review: false,
};

const WORKSPACE_DETAIL = {
  incident: INCIDENT_1,
  reports: [
    {
      id: 'rep_1',
      tracking_ref: 'PIC-2026-000101',
      reporter_user_id: 'cust_1',
      title: 'Spinner stuck on payment approval',
      description: 'Waited 30s on checkout modal.',
      category: 'payment',
      steps_to_reproduce: '1. Tap Pay\n2. Screen stalls',
      device_browser_info: null,
      ai_status: 'completed',
      duplicate_confidence: 0.78,
      duplicate_review_status: 'needs_review',
      status: 'under_review',
      attachments: [
        {
          id: 'att_1',
          url: '/api/v1/apps/app_1/attachments/att_1',
          mime_type: 'image/png',
        },
      ],
      followups: [],
      ai_investigation: {
        id: 'inv_1',
        structured_summary: 'Payment callback likely timed out waiting for approval.',
        confirmed_facts: ['Customer clicked Pay', 'Approval modal spun indefinitely'],
        missing_information: ['Exact Pi SDK SDK version on client'],
        ai_hypotheses: [
          {
            title: 'Callback timeout too short',
            likelihood: 'high',
            reasoning: 'Matches user hang immediately after approval.',
          },
        ],
        recommended_severity: 'critical',
        severity_reasoning: 'Blocks Pi checkout completion.',
        debugging_steps: ['Inspect callback timeout config'],
        potential_solutions: ['Increase timeout window to 15s'],
        verification_checklist: ['Test end-to-end payment completion'],
        model_name: 'gemini-2.5-flash',
        prompt_version: 'v1',
        created_at: '2026-12-08T10:05:00Z',
      },
      created_at: '2026-12-08T10:00:00Z',
    },
  ],
};

function stubAuth(role = 'owner') {
  return {
    user: { id: 'u1', pi_uid: 'pi_1', pi_username: 'alice_dev' },
    organizations: [{ organization_id: 'org_1', role }],
  };
}

describe('Developer Dashboard & Incident Workspace', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders dashboard KPI metrics and filters incident list', async () => {
    const fetchMock = vi.fn(async (url) => {
      const target = String(url);
      if (target.endsWith('/auth/me')) {
        return { ok: true, status: 200, json: async () => stubAuth('owner') };
      }
      if (target.endsWith('/apps/app_1')) {
        return { ok: true, status: 200, json: async () => APP_1 };
      }
      if (target.endsWith('/apps/app_1/dashboard')) {
        return { ok: true, status: 200, json: async () => DASHBOARD_PAYLOAD };
      }
      if (target.includes('/apps/app_1/incidents?')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            items: [INCIDENT_1, INCIDENT_2],
            pagination: { page: 1, page_size: 20, total_items: 2, total_pages: 1 },
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <MemoryRouter initialEntries={['/apps/app_1/dashboard']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /pimart wallet dashboard/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('Total Reports')).toBeInTheDocument();
    expect(screen.getByText('Checkout payment callback hangs')).toBeInTheDocument();
    expect(screen.getByText('Duplicate Review')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/search incidents/i), {
      target: { value: 'callback' },
    });

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('q=callback'),
        expect.anything(),
      );
    });
  });

  it('separates confirmed facts from AI hypotheses, confirms duplicate, and saves resolution', async () => {
    const fetchMock = vi.fn(async (url, options = {}) => {
      const target = String(url);
      if (target.endsWith('/auth/me')) {
        return { ok: true, status: 200, json: async () => stubAuth('owner') };
      }
      if (target.endsWith('/apps/app_1')) {
        return { ok: true, status: 200, json: async () => APP_1 };
      }
      if (target.endsWith('/apps/app_1/incidents/inc_1') && !options.method) {
        return { ok: true, status: 200, json: async () => WORKSPACE_DETAIL };
      }
      if (target.includes('/apps/app_1/incidents?')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            items: [INCIDENT_1, INCIDENT_2],
            pagination: { page: 1, page_size: 25, total_items: 2, total_pages: 1 },
          }),
        };
      }
      if (target.endsWith('/reports/rep_1/duplicate-decision') && options.method === 'POST') {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            report_id: 'rep_1',
            incident_id: 'inc_1',
            duplicate_review_status: 'confirmed',
          }),
        };
      }
      if (target.endsWith('/incidents/inc_1') && options.method === 'PATCH') {
        return {
          ok: true,
          status: 200,
          json: async () => ({ ...INCIDENT_1, status: 'resolved' }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <MemoryRouter initialEntries={['/apps/app_1/incidents/inc_1']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /checkout payment callback hangs/i }),
    ).toBeInTheDocument();
    expect(screen.getByText(/ai suggestion — verify before fixing/i)).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Confirmed Facts' })).toHaveTextContent(
      'Customer clicked Pay',
    );
    expect(screen.getByRole('region', { name: 'AI Hypotheses' })).toHaveTextContent(
      'Callback timeout too short',
    );
    expect(screen.getByAltText(/screenshot for pic-2026-000101/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /confirm same incident/i }));
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining('/apps/app_1/reports/rep_1/duplicate-decision'),
        expect.objectContaining({ method: 'POST', body: JSON.stringify({ decision: 'confirm' }) }),
      );
    });

    fireEvent.change(screen.getByLabelText(/incident status/i), { target: { value: 'resolved' } });
    fireEvent.change(screen.getByLabelText(/actual root cause/i), {
      target: { value: 'Webhook retry timeout was too short' },
    });
    fireEvent.click(screen.getByRole('button', { name: /save resolution/i }));

    expect(await screen.findByText(/incident resolution details saved/i)).toBeInTheDocument();
  });

  it('enforces read-only mode for viewer role on Incident Workspace', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
          return { ok: true, status: 200, json: async () => stubAuth('viewer') };
        }
        if (target.endsWith('/apps/app_1')) {
          return { ok: true, status: 200, json: async () => APP_1 };
        }
        if (target.endsWith('/apps/app_1/incidents/inc_1')) {
          return { ok: true, status: 200, json: async () => WORKSPACE_DETAIL };
        }
        if (target.includes('/apps/app_1/incidents?')) {
          return { ok: true, status: 200, json: async () => ({ items: [], pagination: null }) };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/apps/app_1/incidents/inc_1']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/read-only viewer access/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /save resolution/i })).not.toBeInTheDocument();
    expect(
      screen.queryByRole('button', { name: /confirm same incident/i }),
    ).not.toBeInTheDocument();
  });
});
