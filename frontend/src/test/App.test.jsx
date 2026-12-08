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
      screen.getByRole('heading', {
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
});
