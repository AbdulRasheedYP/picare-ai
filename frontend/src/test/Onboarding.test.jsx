import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('Onboarding & App Registration Flow', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('prompts unauthenticated visitors on /onboarding to sign in with Pi', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: { code: 'UNAUTHORIZED', message: 'Auth required' } }),
      }),
    );

    render(
      <MemoryRouter initialEntries={['/onboarding']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /developer & business onboarding/i }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /sign in with pi/i })).toBeInTheDocument();
  });

  it('allows authenticated developer to create org and register app with reporting URL', async () => {
    const fetchMock = vi.fn(async (url, options = {}) => {
      const target = String(url);
      if (target.endsWith('/auth/me')) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            user: { id: 'u1', pi_uid: 'pi_1', pi_username: 'alice_pi' },
            organizations: [],
          }),
        };
      }
      if (target.endsWith('/orgs') && (!options.method || options.method === 'GET')) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (target.endsWith('/orgs') && options.method === 'POST') {
        return {
          ok: true,
          status: 201,
          json: async () => ({
            id: 'org_1',
            name: 'PiPay Labs',
            slug: 'pipay-labs',
            role: 'owner',
            created_at: '2026-12-08T10:00:00Z',
          }),
        };
      }
      if (target.endsWith('/orgs/org_1/apps') && (!options.method || options.method === 'GET')) {
        return { ok: true, status: 200, json: async () => [] };
      }
      if (target.endsWith('/orgs/org_1/apps') && options.method === 'POST') {
        return {
          ok: true,
          status: 201,
          json: async () => ({
            id: 'app_1',
            organization_id: 'org_1',
            name: 'PiMart Checkout',
            description: 'Storefront app',
            app_identifier: 'app_9f8c7d12',
            reporting_slug: 'pimart-checkout',
            reporting_url: 'https://picare.example.com/report/pimart-checkout',
            pi_app_url: null,
            is_active: true,
            settings: {},
            created_at: '2026-12-08T10:01:00Z',
          }),
        };
      }
      return { ok: false, status: 404, json: async () => ({}) };
    });

    vi.stubGlobal('fetch', fetchMock);

    render(
      <MemoryRouter initialEntries={['/onboarding']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText('@alice_pi')).toBeInTheDocument();
    expect(await screen.findByText(/no organizations yet/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/organization name/i), {
      target: { value: 'PiPay Labs' },
    });
    expect(screen.getByLabelText(/organization slug/i)).toHaveValue('pipay-labs');

    fireEvent.click(screen.getByRole('button', { name: /create organization/i }));

    expect(await screen.findByText(/register pi application/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/application name/i), {
      target: { value: 'PiMart Checkout' },
    });
    fireEvent.click(screen.getByRole('button', { name: /generate reporting link/i }));

    await waitFor(() => {
      expect(
        screen.getByText('https://picare.example.com/report/pimart-checkout'),
      ).toBeInTheDocument();
    });
    expect(screen.getByText('app_9f8c7d12')).toBeInTheDocument();
  });

  it('shows registered apps and supports navigating wizard steps for returning developers', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url) => {
        const target = String(url);
        if (target.endsWith('/auth/me')) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              user: { id: 'u1', pi_uid: 'pi_1', pi_username: 'alice_pi' },
              organizations: [],
            }),
          };
        }
        if (target.endsWith('/orgs')) {
          return {
            ok: true,
            status: 200,
            json: async () => [
              {
                id: 'org_1',
                name: 'PiPay Labs',
                slug: 'pipay-labs',
                role: 'owner',
                created_at: '2026-12-08T10:00:00Z',
              },
            ],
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
                description: 'Storefront app',
                app_identifier: 'app_9f8c7d12',
                reporting_slug: 'pimart-checkout',
                reporting_url: 'https://picare.example.com/report/pimart-checkout',
                is_active: true,
                settings: {},
              },
            ],
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/onboarding']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText(/registered applications/i)).toBeInTheDocument();
    expect(screen.getByText('PiMart Checkout')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /\+ new application/i }));
    expect(
      await screen.findByRole('heading', { name: /register pi application/i }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /back to organization/i }));
    expect(
      await screen.findByRole('heading', { name: /select an organization/i }),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /continue with pipay labs/i }));
    expect(
      await screen.findByRole('heading', { name: /register pi application/i }),
    ).toBeInTheDocument();
  });
});
