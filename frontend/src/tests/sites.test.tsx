import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as siteApi from '../api/siteApi';
import * as authApi from '../api/authApi';
import { ApiError } from '../api/apiClient';
import { AuthProvider } from '../auth/AuthProvider';
import { SiteFormModal } from '../pages/SiteFormModal';
import { SitesPage } from '../pages/SitesPage';
import { MOCK_ADMIN_USER, setMockToken } from './helpers';

function wrapper({ children }: { children: React.ReactNode }) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return <MemoryRouter><AuthProvider>{children}</AuthProvider></MemoryRouter>;
}

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

const MOCK_SITE = {
  id: 1, name: 'Alpha Site', site_code: 'ALP-001', address: '123 Main St',
  site_type_id: 1, budget: '500000', is_active: true, created_at: '2024-01-01T00:00:00Z',
};

describe('SitesPage', () => {
  it('shows site name in table after load', async () => {
    vi.spyOn(siteApi, 'listSitesPage').mockResolvedValue({ items: [MOCK_SITE], total: 1, page: 1, page_size: 10, total_pages: 1 });
    render(<SitesPage />, { wrapper });
    await waitFor(() => expect(screen.getByText('Alpha Site')).toBeInTheDocument());
  });

  it('shows empty state when no sites', async () => {
    vi.spyOn(siteApi, 'listSitesPage').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 10, total_pages: 0 });
    render(<SitesPage />, { wrapper });
    await waitFor(() => expect(screen.getByText(/no sites yet/i)).toBeInTheDocument());
  });

  it('shows error banner on failure', async () => {
    vi.spyOn(siteApi, 'listSitesPage').mockRejectedValue(new Error('Network error'));
    render(<SitesPage />, { wrapper });
    await waitFor(() => expect(screen.getByText('Network error')).toBeInTheDocument());
  });
});

describe('SiteFormModal -- validation', () => {
  it('shows error when name is blank', async () => {
    render(
      <MemoryRouter>
        <SiteFormModal mode='create' onClose={() => {}} onSuccess={() => {}} />
      </MemoryRouter>
    );
    await userEvent.click(screen.getByText('Save'));
    expect(await screen.findByText('Name is required')).toBeInTheDocument();
  });

  it('shows error when site_code is blank on create', async () => {
    render(
      <MemoryRouter>
        <SiteFormModal mode='create' onClose={() => {}} onSuccess={() => {}} />
      </MemoryRouter>
    );
    await userEvent.type(screen.getByLabelText('Site Name'), 'Test Site');
    await userEvent.click(screen.getByText('Save'));
    expect(await screen.findByText('Site code is required')).toBeInTheDocument();
  });

  it('shows 409 conflict on site_code field', async () => {
    vi.spyOn(siteApi, 'createSite').mockRejectedValue(new ApiError('Site code already exists', 409));
    render(
      <MemoryRouter>
        <SiteFormModal mode='create' onClose={() => {}} onSuccess={() => {}} />
      </MemoryRouter>
    );
    await userEvent.type(screen.getByLabelText('Site Name'), 'Test Site');
    await userEvent.type(screen.getByLabelText('Site Code'), 'ALP-001');
    const select = screen.getByLabelText('Site Type');
    await userEvent.selectOptions(select, '1');
    await userEvent.click(screen.getByText('Save'));
    expect(await screen.findByText('Site code already exists')).toBeInTheDocument();
  });

  it('calls onSuccess on successful create', async () => {
    vi.spyOn(siteApi, 'createSite').mockResolvedValue(MOCK_SITE);
    const onSuccess = vi.fn();
    render(
      <MemoryRouter>
        <SiteFormModal mode='create' onClose={() => {}} onSuccess={onSuccess} />
      </MemoryRouter>
    );
    await userEvent.type(screen.getByLabelText('Site Name'), 'Alpha Site');
    await userEvent.type(screen.getByLabelText('Site Code'), 'ALP-001');
    const select = screen.getByLabelText('Site Type');
    await userEvent.selectOptions(select, '1');
    await userEvent.click(screen.getByText('Save'));
    await waitFor(() => expect(onSuccess).toHaveBeenCalledWith(MOCK_SITE));
  });
});
