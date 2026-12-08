import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('Unified Settings Section & RBAC Roles Matrix', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('switches across General & App, Team & Roles matrix, and Plan & Pi Billing via sidebar', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              user: { id: 'u1', pi_uid: 'pi_owner', pi_username: 'owner_pi' },
              organizations: [
                {
                  organization_id: 'org_1',
                  name: 'PiMart Studio',
                  slug: 'pimart-studio',
                  role: 'owner',
                  plan: 'free',
                },
              ],
            }),
          };
        }
        if (target.endsWith('/orgs/org_1/apps')) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                id: 'app_1',
                organization_id: 'org_1',
                name: 'PiMart Checkout',
                description: 'Checkout',
                app_identifier: 'app_p1',
                reporting_slug: 'pimart',
                reporting_url: 'https://picare.example.com/report/pimart',
                pi_app_url: 'https://pimart.pinet.com',
                is_active: true,
                settings: {},
              },
            ],
          };
        }
        if (target.endsWith('/orgs/org_1/members')) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                id: 'mem_1',
                organization_id: 'org_1',
                user_id: 'u1',
                pi_username: 'owner_pi',
                role: 'owner',
              },
            ],
          };
        }
        if (target.endsWith('/payments/history')) {
          return { ok: true, status: 200, json: async () => [] };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/settings']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /general & app settings/i }),
    ).toBeInTheDocument();
    expect(await screen.findByDisplayValue('PiMart Checkout')).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('link', { name: /team & roles/i })[0]);
    expect(
      await screen.findByRole('heading', { name: /team members & access roles/i }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('heading', { name: /role permissions matrix/i }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('link', { name: /plan & pi billing/i })[0]);
    expect(
      await screen.findByRole('heading', { name: /^plan & pi payments$/i, level: 1 }),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole('heading', { name: /workspace tier comparison/i }),
    ).toBeInTheDocument();
  });
});
