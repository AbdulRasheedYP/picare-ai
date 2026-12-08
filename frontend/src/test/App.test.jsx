import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../context/AuthContext';

describe('PiCare AI Frontend Routes', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders landing page headline, Pi sign-in CTA, and features', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: { code: 'UNAUTHORIZED', message: 'Not signed in' } }),
      }),
    );

    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', {
        name: /turn user bug reports into structured developer intelligence/i,
      }),
    ).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: /sign in with pi/i })).toBeInTheDocument();
    expect(screen.getByText(/simple reporting portal/i)).toBeInTheDocument();
  });

  it('renders privacy policy route', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        json: async () => ({ error: { code: 'UNAUTHORIZED', message: 'Not signed in' } }),
      }),
    );

    render(
      <MemoryRouter initialEntries={['/privacy']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByRole('heading', { name: /privacy policy/i })).toBeInTheDocument();
    expect(screen.getByText(/exif\/gps location metadata/i)).toBeInTheDocument();
    expect(screen.getByText(/secret redaction/i)).toBeInTheDocument();
    expect(screen.getByText(/strict multi-tenant isolation/i)).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /onboarding/i })).toBeInTheDocument();
  });

  it('renders authenticated Workspace Hub with apps directly on /', async () => {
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
              { id: 'org_1', name: 'PiMart Labs', slug: 'pimart-labs', role: 'owner', plan: 'pro' },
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
                description: 'Checkout portal',
                app_identifier: 'app_123',
                reporting_slug: 'pimart-checkout',
                reporting_url: 'http://localhost:5173/report/pimart-checkout',
                is_active: true,
              },
            ],
          };
        }
        return { ok: false, status: 404, json: async () => ({}) };
      }),
    );

    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole('heading', { name: /picare ai workspace hub/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText('PiMart Checkout')).toBeInTheDocument();
    expect(screen.getByText('PRO Workspace')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /open dashboard/i })).toHaveAttribute(
      'href',
      '/apps/app_1/dashboard',
    );
  });
});
