import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AppRoutes } from '../App';

describe('PiCare AI Frontend Skeleton', () => {
  it('renders landing page headline and features', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(
      screen.getByRole('heading', {
        name: /turn user bug reports into structured developer intelligence/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/simple reporting portal/i)).toBeInTheDocument();
  });

  it('renders privacy policy route', () => {
    render(
      <MemoryRouter initialEntries={['/privacy']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(screen.getByRole('heading', { name: /privacy policy/i })).toBeInTheDocument();
  });
});
