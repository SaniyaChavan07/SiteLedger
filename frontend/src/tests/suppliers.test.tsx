import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import * as supplierApi from '../api/supplierApi';
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import { SuppliersPage } from '../pages/SuppliersPage';
import { SupplierFormModal } from '../pages/SupplierFormModal';
import { MOCK_ADMIN_USER, setMockToken } from './helpers';

function wrapper({ children }: { children: React.ReactNode }) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return <MemoryRouter><AuthProvider>{children}</AuthProvider></MemoryRouter>;
}

afterEach(() => { vi.restoreAllMocks(); sessionStorage.clear(); });

const MOCK_SUPPLIER = {
  id: 1, name: 'Acme Corp', contact_name: 'Bob', phone: '9999', email: 'bob@acme.com',
  address: null, gstin: null, is_active: true, created_at: '2024-01-01T00:00:00Z',
};

describe('SuppliersPage', () => {
  it('shows supplier name', async () => {
    vi.spyOn(supplierApi, 'listSuppliersPage').mockResolvedValue({ items: [MOCK_SUPPLIER], total: 1, page: 1, page_size: 10, total_pages: 1 });
    render(<SuppliersPage />, { wrapper });
    await waitFor(() => expect(screen.getByText('Acme Corp')).toBeInTheDocument());
  });

  it('opens edit modal with supplier name pre-filled', async () => {
    vi.spyOn(supplierApi, 'listSuppliersPage').mockResolvedValue({ items: [MOCK_SUPPLIER], total: 1, page: 1, page_size: 10, total_pages: 1 });
    render(<SuppliersPage />, { wrapper });
    await waitFor(() => screen.getByText('Acme Corp'));
    await userEvent.click(screen.getByRole('button', { name: /edit/i }));
    expect(screen.getByDisplayValue('Acme Corp')).toBeInTheDocument();
  });
});

describe('SupplierFormModal', () => {
  it('shows error when name is blank', async () => {
    render(<MemoryRouter><SupplierFormModal mode='create' onClose={() => {}} onSuccess={() => {}} /></MemoryRouter>);
    await userEvent.click(screen.getByText('Save'));
    expect(await screen.findByText('Supplier name is required')).toBeInTheDocument();
  });

  it('calls createSupplier with correct payload', async () => {
    const spy = vi.spyOn(supplierApi, 'createSupplier').mockResolvedValue(MOCK_SUPPLIER);
    const onSuccess = vi.fn();
    render(<MemoryRouter><SupplierFormModal mode='create' onClose={() => {}} onSuccess={onSuccess} /></MemoryRouter>);
    await userEvent.type(screen.getByLabelText('Supplier Name'), 'Acme Corp');
    await userEvent.click(screen.getByText('Save'));
    await waitFor(() => expect(spy).toHaveBeenCalledWith(expect.objectContaining({ name: 'Acme Corp' })));
    expect(onSuccess).toHaveBeenCalled();
  });

  it('calls updateSupplier in edit mode', async () => {
    const spy = vi.spyOn(supplierApi, 'updateSupplier').mockResolvedValue(MOCK_SUPPLIER);
    const onSuccess = vi.fn();
    render(<MemoryRouter><SupplierFormModal mode='edit' supplier={MOCK_SUPPLIER} onClose={() => {}} onSuccess={onSuccess} /></MemoryRouter>);
    await userEvent.clear(screen.getByLabelText('Supplier Name'));
    await userEvent.type(screen.getByLabelText('Supplier Name'), 'New Name');
    await userEvent.click(screen.getByText('Save'));
    await waitFor(() => expect(spy).toHaveBeenCalledWith(1, expect.objectContaining({ name: 'New Name' })));
  });
});
