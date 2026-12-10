/**
 * Day 9 / Day 10 - Expense management tests.
 *
 * Router architecture note:
 *   renderWithOperator(ui, path) and renderWithAdmin(ui, path) each provide
 *   exactly ONE MemoryRouter + AuthProvider.  Tests MUST NOT wrap the
 *   component in an additional MemoryRouter - pass the route path as the
 *   second argument.  Two nested routers cause a React Router v7 error.
 *
 * Fix summary:
 *   - Validation tests replaced getByText('Alpha Site') with
 *     getByRole('option', {name:/Alpha Site/}) - the option full text is
 *     'ALP-001 - Alpha Site', so exact text matching fails.
 *   - Edit-mode and detail tests removed the inner MemoryRouter and pass
 *     the path string as the second arg to renderWithOperator/renderWithAdmin.
 *   - approveExpense assertion uses toHaveBeenCalledWith(3, null).
 */

import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Routes, Route } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import * as expenseApi from '../api/expenseApi';
import * as siteApi from '../api/siteApi';
import * as supplierApi from '../api/supplierApi';
import * as categoryApi from '../api/categoryApi';
import * as userApi from '../api/userApi';
import * as paymentApi from '../api/paymentApi';
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import {
  ExpenseFormPage,
  ExpenseDetailPage,
  MyExpensesPage,
  AdminPendingPage,
  AdminExpenseReviewPage,
  AdminPaymentsPage,
} from '../pages/expenses';
import { RequireRole } from '../guards';
import {
  MOCK_ADMIN_USER,
  MOCK_OPERATOR_USER,
  setMockToken,
} from './helpers';
import type { OperatorExpenseOut, AdminExpenseOut, ApprovalEventOut } from '../types/expenses';

// -- Shared mock data ---------------------------------------------------------

const MOCK_SITE = {
  id: 1, name: 'Alpha Site', site_code: 'ALP-001', address: null,
  site_type_id: 1, budget: '500000', is_active: true, created_at: '2024-01-01T00:00:00Z',
};
const MOCK_SUPPLIER = {
  id: 1, name: 'BuildCo', contact_name: null, phone: null, email: null,
  address: null, gstin: null, is_active: true, created_at: '2024-01-01T00:00:00Z',
};
const MOCK_CATEGORY = {
  id: 1, name: 'Materials', description: null, site_type_id: null,
  is_active: true, created_at: '2024-01-01T00:00:00Z',
};
const MOCK_ITEM = {
  id: 1, item_name: 'Cement', unit: 'bags', quantity: '10', unit_price: '500',
  line_total: '5000', material_id: null,
};
const MOCK_DRAFT: OperatorExpenseOut = {
  id: 1,
  expense_number: 'EXP-AABBCCDD',
  site_id: 1, supplier_id: 1, category_id: 1, contract_id: null,
  created_by: 2,
  supplier_invoice_number: null, invoice_date: null, notes: 'Test expense',
  additional_charges: '0', subtotal: '5000', total_amount: '5000',
  approval_status: 'DRAFT',
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z',
  submitted_at: null,
  items: [MOCK_ITEM],
  attachments: [],
};
const MOCK_RETURNED: OperatorExpenseOut = {
  ...MOCK_DRAFT, id: 2, expense_number: 'EXP-RRRR0001', approval_status: 'RETURNED',
};
const MOCK_SUBMITTED: OperatorExpenseOut = {
  ...MOCK_DRAFT, id: 3, expense_number: 'EXP-SUB0001',
  approval_status: 'SUBMITTED', submitted_at: '2024-01-02T00:00:00Z',
};
const MOCK_ADMIN_EXPENSE: AdminExpenseOut = {
  ...MOCK_SUBMITTED, total_paid: '0', outstanding: '5000', payment_status: 'NOT_PAID',
};
const MOCK_HISTORY: ApprovalEventOut[] = [{
  id: 1, expense_id: 3, admin_id: 1, decision: 'RETURNED',
  reason: 'Missing invoice', payment_mode: null, payment_amount: null,
  created_at: '2024-01-03T00:00:00Z',
}];

// -- Render helpers ----------------------------------------------------------
// Each provides exactly ONE MemoryRouter + AuthProvider.
// Pass route path as the SECOND argument; pass route pattern as the THIRD argument
// when the component uses useParams() (e.g., ':id', ':id/edit').
// Never wrap the component in an additional MemoryRouter.

function renderWithOperator(
  ui: React.ReactElement,
  path = '/',
  routePattern?: string
) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  const wrapped = routePattern ? (
    <Routes>
      <Route path={routePattern} element={ui} />
    </Routes>
  ) : ui;
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{wrapped}</AuthProvider>
    </MemoryRouter>
  );
}

function renderWithAdmin(
  ui: React.ReactElement,
  path = '/',
  routePattern?: string
) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  const wrapped = routePattern ? (
    <Routes>
      <Route path={routePattern} element={ui} />
    </Routes>
  ) : ui;
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{wrapped}</AuthProvider>
    </MemoryRouter>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
});

// -- 1. Expense form validation -----------------------------------------------
// Wait condition uses getByRole('option', {name:/Alpha Site/}) because the
// full option text 'ALP-001 - Alpha Site' does not match exact getByText.

describe('ExpenseFormPage - validation', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('shows a reference-data error instead of remaining on the loading spinner', async () => {
    vi.spyOn(siteApi, 'listSites').mockRejectedValue(new Error('Sites unavailable'));
    renderWithOperator(<ExpenseFormPage />);
    expect(await screen.findByText('Sites unavailable')).toBeInTheDocument();
  });

  it('shows site error when no site selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Site is required')).toBeInTheDocument();
  });

  it('shows supplier error when no supplier selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Supplier is required')).toBeInTheDocument();
  });

  it('shows category error when no category selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Category is required')).toBeInTheDocument();
  });

  it('shows item_name required error', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    const reqErrors = screen.getAllByText('Required');
    expect(reqErrors.length).toBeGreaterThan(0);
  });

  it('shows quantity > 0 validation error', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    const qtyInputs = screen.getAllByLabelText('Quantity');
    await userEvent.clear(qtyInputs[0]);
    await userEvent.type(qtyInputs[0], '-1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Must be > 0')).toBeInTheDocument();
  });

  it('shows unit_price >= 0 validation error', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    const nameInputs = screen.getAllByLabelText('Item name');
    await userEvent.type(nameInputs[0], 'Cement');
    const unitInputs = screen.getAllByLabelText('Unit');
    await userEvent.type(unitInputs[0], 'bags');
    const qtyInputs = screen.getAllByLabelText('Quantity');
    await userEvent.clear(qtyInputs[0]);
    await userEvent.type(qtyInputs[0], '5');
    const priceInputs = screen.getAllByLabelText('Unit price');
    await userEvent.clear(priceInputs[0]);
    await userEvent.type(priceInputs[0], '-10');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Must be ≥ 0')).toBeInTheDocument();
  });

  it('rejects negative additional charges', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    const chargesInput = screen.getByLabelText('Additional Charges (₹)');
    await userEvent.clear(chargesInput);
    await userEvent.type(chargesInput, '-1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Must be ≥ 0', { selector: '#ef-addl-error' }))
      .toBeInTheDocument();
  });
});

// -- 2. Add / remove line items -----------------------------------------------

describe('ExpenseFormPage - line items', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('adds a new line item row', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('+ Add Item'));
    const before = screen.getAllByLabelText('Item name').length;
    await userEvent.click(screen.getByText('+ Add Item'));
    expect(screen.getAllByLabelText('Item name').length).toBe(before + 1);
  });

  it('removes a line item row (but keeps at least one)', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('+ Add Item'));
    await userEvent.click(screen.getByText('+ Add Item'));
    const rows = screen.getAllByLabelText('Remove line item');
    expect(rows.length).toBe(2);
    expect(rows[0]).not.toBeDisabled();
    await userEvent.click(rows[0]);
    expect(screen.getAllByLabelText('Remove line item').length).toBe(1);
  });

  it('disables the remove button when only one row remains', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('+ Add Item'));
    expect(screen.getByLabelText('Remove line item')).toBeDisabled();
  });
});

// -- 3. API expense creation --------------------------------------------------

describe('ExpenseFormPage - create API call', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('calls createExpense and navigates to detail on success', async () => {
    const createMock = vi.spyOn(expenseApi, 'createExpense').mockResolvedValue(MOCK_DRAFT);
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    const nameInputs = screen.getAllByLabelText('Item name');
    await userEvent.type(nameInputs[0], 'Cement');
    const unitInputs = screen.getAllByLabelText('Unit');
    await userEvent.type(unitInputs[0], 'bags');
    const qtyInputs = screen.getAllByLabelText('Quantity');
    await userEvent.clear(qtyInputs[0]);
    await userEvent.type(qtyInputs[0], '10');
    const priceInputs = screen.getAllByLabelText('Unit price');
    await userEvent.clear(priceInputs[0]);
    await userEvent.type(priceInputs[0], '500');
    await userEvent.click(screen.getByText('Save as Draft'));
    await waitFor(() => expect(createMock).toHaveBeenCalledOnce());
  });

  it('shows error when createExpense fails', async () => {
    vi.spyOn(expenseApi, 'createExpense').mockRejectedValue(new Error('Server error'));
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() =>
      expect(screen.getByRole('option', { name: /Alpha Site/ })).toBeInTheDocument()
    );
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    const nameInputs = screen.getAllByLabelText('Item name');
    await userEvent.type(nameInputs[0], 'Cement');
    const unitInputs = screen.getAllByLabelText('Unit');
    await userEvent.type(unitInputs[0], 'bags');
    const qtyInputs = screen.getAllByLabelText('Quantity');
    await userEvent.clear(qtyInputs[0]);
    await userEvent.type(qtyInputs[0], '5');
    const priceInputs = screen.getAllByLabelText('Unit price');
    await userEvent.clear(priceInputs[0]);
    await userEvent.type(priceInputs[0], '100');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Server error')).toBeInTheDocument();
  });
});

// -- 4. Expense editing -------------------------------------------------------
// Pass path as second arg - no inner MemoryRouter needed.
// ExpenseFormPage reads useParams() from the outer MemoryRouter.

describe('ExpenseFormPage - edit mode', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('prefills form with DRAFT expense data', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/1/edit', '/operator/my-expenses/:id/edit');
    await waitFor(() => expect(screen.getByText('Save Changes')).toBeInTheDocument());
  });

  it('shows error when trying to edit SUBMITTED expense', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_SUBMITTED);
    renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/3/edit', '/operator/my-expenses/:id/edit');
    await waitFor(() =>
      expect(screen.getByText(/Cannot edit an expense with status SUBMITTED/i)).toBeInTheDocument()
    );
  });
});

// -- 5. Returned expense display ----------------------------------------------

describe('ExpenseDetailPage - returned expense', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows returned for correction banner', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_RETURNED);
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/2', '/operator/my-expenses/:id');
    await waitFor(() =>
      expect(screen.getByText(/Returned for correction/i)).toBeInTheDocument()
    );
  });
});

// -- 6. Submitted expense cannot be edited ------------------------------------

describe('ExpenseDetailPage - submitted expense', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('does not show Edit button for SUBMITTED expense', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_SUBMITTED);
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/3', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByText('EXP-SUB0001'));
    expect(screen.queryByText('Edit')).not.toBeInTheDocument();
  });
});

// -- 7. Invoice file validation -----------------------------------------------

describe('ExpenseDetailPage - invoice file validation', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows error for disallowed file type', async () => {
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByTestId('file-input'));
    const badFile = new File(['content'], 'doc.docx', {
      type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    });
    fireEvent.change(screen.getByTestId('file-input'), { target: { files: [badFile] } });
    await waitFor(() =>
      expect(screen.getByText(/only pdf, jpeg and png/i)).toBeInTheDocument()
    );
  });

  it('shows error for oversized file', async () => {
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByTestId('file-input'));
    const bigContent = new Uint8Array(5 * 1024 * 1024 + 1);
    const bigFile = new File([bigContent], 'big.pdf', { type: 'application/pdf' });
    Object.defineProperty(bigFile, 'size', { value: 5 * 1024 * 1024 + 1 });
    fireEvent.change(screen.getByTestId('file-input'), { target: { files: [bigFile] } });
    await waitFor(() =>
      expect(screen.getByText(/5 mb/i)).toBeInTheDocument()
    );
  });
});

// -- 8. Invoice upload failure ------------------------------------------------

describe('ExpenseDetailPage - upload failure', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows upload error message on failure', async () => {
    vi.spyOn(expenseApi, 'uploadAttachment').mockRejectedValue(new Error('Upload error'));
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByTestId('file-input'));
    const file = new File(['data'], 'invoice.pdf', { type: 'application/pdf' });
    fireEvent.change(screen.getByTestId('file-input'), { target: { files: [file] } });
    await waitFor(() =>
      expect(screen.getByText('Upload error')).toBeInTheDocument()
    );
  });
});

// -- 9. Invoice download -----------------------------------------------------

describe('ExpenseDetailPage - download', () => {
  const expenseWithAttachment: OperatorExpenseOut = {
    ...MOCK_DRAFT,
    attachments: [{
      id: 10, expense_id: 1, original_filename: 'invoice.pdf',
      mime_type: 'application/pdf', file_size_bytes: 1024,
      uploaded_at: '2024-01-02T00:00:00Z',
    }],
  };

  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(expenseWithAttachment);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('calls downloadAttachment when Download is clicked', async () => {
    const downloadMock = vi.spyOn(expenseApi, 'downloadAttachment').mockResolvedValue(undefined);
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByText('invoice.pdf'));
    await userEvent.click(screen.getByText('Download'));
    await waitFor(() => expect(downloadMock).toHaveBeenCalledWith(10));
  });

  it('shows error on download failure', async () => {
    vi.spyOn(expenseApi, 'downloadAttachment').mockRejectedValue(new Error('Download failed'));
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByText('invoice.pdf'));
    await userEvent.click(screen.getByText('Download'));
    await waitFor(() => expect(screen.getByText('Download failed')).toBeInTheDocument());
  });
});

// -- 10. Expense submission ---------------------------------------------------

describe('ExpenseDetailPage - submission', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows submit confirmation dialog', async () => {
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByText('Submit for Approval'));
    await userEvent.click(screen.getByText('Submit for Approval'));
    expect(await screen.findByText('Submit Expense')).toBeInTheDocument();
  });

  it('calls submitExpense and shows success message', async () => {
    const submitMock = vi.spyOn(expenseApi, 'submitExpense').mockResolvedValue(MOCK_SUBMITTED);
    vi.spyOn(expenseApi, 'getExpense')
      .mockResolvedValueOnce(MOCK_DRAFT)
      .mockResolvedValueOnce(MOCK_SUBMITTED);
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/1', '/operator/my-expenses/:id');
    await waitFor(() => screen.getByText('Submit for Approval'));
    await userEvent.click(screen.getByText('Submit for Approval'));
    await waitFor(() => screen.getByText('Submit Expense'));
    await userEvent.click(screen.getByText('Submit'));
    await waitFor(() => expect(submitMock).toHaveBeenCalledWith(1));
    await waitFor(() =>
      expect(screen.getByText(/submitted successfully/i)).toBeInTheDocument()
    );
  });
});

// -- 11. Operator cannot access another user's expense ------------------------

describe('ExpenseDetailPage - access control', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows error when API returns 403', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockRejectedValue(new Error('Access denied'));
    renderWithOperator(<ExpenseDetailPage />, '/operator/my-expenses/999', '/operator/my-expenses/:id');
    await waitFor(() =>
      expect(screen.getByText('Access denied')).toBeInTheDocument()
    );
  });
});

// -- 12. Admin pending queue --------------------------------------------------

describe('AdminPendingPage', () => {
  it('shows pending expenses in table', async () => {
    vi.spyOn(expenseApi, 'listPendingExpensesPage').mockResolvedValue({ items: [MOCK_ADMIN_EXPENSE], total: 1, page: 1, page_size: 10, total_pages: 1 });
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText('EXP-SUB0001')).toBeInTheDocument()
    );
  });

  it('shows empty state when no pending expenses', async () => {
    vi.spyOn(expenseApi, 'listPendingExpensesPage').mockResolvedValue({ items: [], total: 0, page: 1, page_size: 10, total_pages: 0 });
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText(/No expenses pending approval/i)).toBeInTheDocument()
    );
  });

  it('shows error on failure', async () => {
    vi.spyOn(expenseApi, 'listPendingExpensesPage').mockRejectedValue(new Error('Network error'));
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText('Network error')).toBeInTheDocument()
    );
  });
});

// -- 13. Admin approve --------------------------------------------------------
// AdminExpenseReviewPage also loads payments for APPROVED expenses.
// MOCK_ADMIN_EXPENSE.approval_status is 'SUBMITTED' so listPayments is NOT called.

describe('AdminExpenseReviewPage - approve', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue([]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('calls approveExpense and shows success', async () => {
    const approveMock = vi.spyOn(expenseApi, 'approveExpense').mockResolvedValue({
      ...MOCK_ADMIN_EXPENSE,
      approval_status: 'APPROVED',
    });
    vi.spyOn(expenseApi, 'getAdminExpense')
      .mockResolvedValueOnce(MOCK_ADMIN_EXPENSE)
      .mockResolvedValueOnce({ ...MOCK_ADMIN_EXPENSE, approval_status: 'APPROVED' });

    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() => screen.getByText('Approve'));
    await userEvent.click(screen.getByText('Approve'));
    await waitFor(() => screen.getByText('Approve Expense'));
    // The last Approve button is in the modal footer
    const btns = screen.getAllByText('Approve');
    await userEvent.click(btns[btns.length - 1]);

    // approveExpense is called with (id, null) - no initial payment
    await waitFor(() => expect(approveMock).toHaveBeenCalledWith(3, null));
    await waitFor(() =>
      expect(screen.getByText(/approved successfully/i)).toBeInTheDocument()
    );
  });
});

// -- 14. Return requires a reason ---------------------------------------------

describe('AdminExpenseReviewPage - return reason', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue([]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('shows error if return reason is empty', async () => {
    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() => screen.getByText('Return'));
    await userEvent.click(screen.getByText('Return'));
    await waitFor(() => screen.getByText('Return Expense'));
    await userEvent.click(screen.getByText('Return to Operator'));
    expect(await screen.findByText('A reason is required to return an expense.')).toBeInTheDocument();
  });

  it('calls returnExpense with reason', async () => {
    const returnMock = vi.spyOn(expenseApi, 'returnExpense').mockResolvedValue({
      ...MOCK_ADMIN_EXPENSE,
      approval_status: 'RETURNED',
    });
    vi.spyOn(expenseApi, 'getAdminExpense')
      .mockResolvedValueOnce(MOCK_ADMIN_EXPENSE)
      .mockResolvedValueOnce({ ...MOCK_ADMIN_EXPENSE, approval_status: 'RETURNED' });
    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() => screen.getByText('Return'));
    await userEvent.click(screen.getByText('Return'));
    await waitFor(() => screen.getByText('Return Expense'));
    await userEvent.type(
      screen.getByPlaceholderText(/describe the issue/i),
      'Missing invoice attachment'
    );
    await userEvent.click(screen.getByText('Return to Operator'));
    await waitFor(() => expect(returnMock).toHaveBeenCalledWith(3, 'Missing invoice attachment'));
  });
});

// -- 15. Reject requires a reason ---------------------------------------------

describe('AdminExpenseReviewPage - reject reason', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue([]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  describe('AdminPaymentsPage - payment proof uploads', () => {
    beforeEach(() => {
      vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue({
        ...MOCK_ADMIN_EXPENSE,
        approval_status: 'APPROVED',
      });
      vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
      vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
      vi.spyOn(paymentApi, 'listPayments').mockResolvedValue([{
        id: 8,
        expense_id: 3,
        recorded_by: 1,
        amount: '100',
        payment_date: '2024-01-02',
        payment_mode: 'CASH',
        reference_number: null,
        remarks: null,
        created_at: '2024-01-02T00:00:00Z',
      }]);
    });

    it('keeps the previous file cleared after an invalid replacement is selected', async () => {
      vi.spyOn(paymentApi, 'listPaymentProofs').mockResolvedValue([{
        id: 10,
        expense_id: 3,
        original_filename: 'proof.pdf',
        mime_type: 'application/pdf',
        file_size_bytes: 4,
        uploaded_at: '2024-01-02T00:00:00Z',
      }]);
      renderWithAdmin(
        <AdminPaymentsPage />,
        '/admin/payments/3',
        '/admin/payments/:expenseId'
      );
      expect(await screen.findByText('proof.pdf')).toBeInTheDocument();
      await userEvent.click(screen.getByText('+ Upload'));

      const fileInput = screen.getByTestId('payment-proof-file-input');
      fireEvent.change(fileInput, {
        target: { files: [new File(['valid'], 'proof.pdf', { type: 'application/pdf' })] },
      });
      expect(screen.getByText(/Selected: proof\.pdf/)).toBeInTheDocument();

      const oversizedFile = new File(['x'], 'large.pdf', { type: 'application/pdf' });
      Object.defineProperty(oversizedFile, 'size', { value: 5 * 1024 * 1024 + 1 });
      fireEvent.change(fileInput, { target: { files: [oversizedFile] } });

      expect(await screen.findByText('File must not exceed 5 MB.')).toBeInTheDocument();
      expect(screen.queryByText(/Selected: proof\.pdf/)).not.toBeInTheDocument();
      expect(screen.getByRole('button', { name: 'Upload Proof' })).toBeDisabled();
    });

    it('shows payment proof lookup failures instead of reporting no files', async () => {
      vi.spyOn(paymentApi, 'listPaymentProofs').mockRejectedValue(new Error('Proof service unavailable'));
      renderWithAdmin(
        <AdminPaymentsPage />,
        '/admin/payments/3',
        '/admin/payments/:expenseId'
      );
      expect(await screen.findByText(/Could not load proof files: Proof service unavailable/))
        .toBeInTheDocument();
    });
  });

  it('shows error if reject reason is empty', async () => {
    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() => screen.getByText('Reject'));
    await userEvent.click(screen.getByText('Reject'));
    await waitFor(() => screen.getByText('Reject Expense'));
    await userEvent.click(screen.getByText('Reject Expense'));
    expect(await screen.findByText('A reason is required to reject an expense.')).toBeInTheDocument();
  });

  it('calls rejectExpense with reason', async () => {
    const rejectMock = vi.spyOn(expenseApi, 'rejectExpense').mockResolvedValue({
      ...MOCK_ADMIN_EXPENSE,
      approval_status: 'REJECTED',
    });
    vi.spyOn(expenseApi, 'getAdminExpense')
      .mockResolvedValueOnce(MOCK_ADMIN_EXPENSE)
      .mockResolvedValueOnce({ ...MOCK_ADMIN_EXPENSE, approval_status: 'REJECTED' });
    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() => screen.getByText('Reject'));
    await userEvent.click(screen.getByText('Reject'));
    await waitFor(() => screen.getByText('Reject Expense'));
    await userEvent.type(
      screen.getByPlaceholderText(/describe why/i),
      'Duplicate expense'
    );
    await userEvent.click(screen.getByText('Reject Expense'));
    await waitFor(() => expect(rejectMock).toHaveBeenCalledWith(3, 'Duplicate expense'));
  });
});

// -- 16. Approval history -----------------------------------------------------

describe('AdminExpenseReviewPage - approval history', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue(MOCK_HISTORY);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('shows approval history events', async () => {
    renderWithAdmin(<AdminExpenseReviewPage />, '/admin/approvals/3', '/admin/approvals/:id');
    await waitFor(() =>
      expect(screen.getByText('Missing invoice')).toBeInTheDocument()
    );
    expect(screen.getByText('Returned')).toBeInTheDocument();
  });
});

// -- 17. Operator cannot access admin approval pages --------------------------

describe('Access control - operator cannot access admin approvals', () => {
  it('RequireRole blocks SITE_OPERATOR from admin-only page', () => {
    setMockToken();
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    render(
      <MemoryRouter initialEntries={['/admin/approvals', '/operator']} initialIndex={0}>
        <AuthProvider>
          <Routes>
            <Route element={<RequireRole role='ADMIN' fallback='/operator' />}>
              <Route path='/admin/approvals' element={<div>Admin only</div>} />
            </Route>
            <Route path='/operator' element={<div>Operator home</div>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    );
    expect(screen.queryByText('Admin only')).not.toBeInTheDocument();
  });
});

// -- 18. Operator response excludes payment information -----------------------

describe('OperatorExpenseOut - no payment fields', () => {
  it('OperatorExpenseOut type does not include payment fields', () => {
    const expense: OperatorExpenseOut = MOCK_DRAFT;
    const e = expense as unknown as Record<string, unknown>;
    expect(e['total_paid']).toBeUndefined();
    expect(e['outstanding']).toBeUndefined();
    expect(e['payment_status']).toBeUndefined();
  });

  it('MyExpensesPage does not render payment columns', async () => {
    vi.spyOn(expenseApi, 'listExpensesPage').mockResolvedValue({ items: [MOCK_DRAFT], total: 1, page: 1, page_size: 10, total_pages: 1 });
    vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
    setMockToken();
    render(
      <MemoryRouter>
        <AuthProvider>
          <MyExpensesPage />
        </AuthProvider>
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('EXP-AABBCCDD'));
    expect(screen.queryByText(/payment/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/outstanding/i)).not.toBeInTheDocument();
  });
});
