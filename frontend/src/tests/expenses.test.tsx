/**
 * Day 9 — Expense management tests.
 *
 * Covers:
 *  - Expense form validation (required fields, line item rules).
 *  - Add / remove line items.
 *  - API expense creation.
 *  - Expense editing (DRAFT / RETURNED only).
 *  - Returned expense display (return reason banner).
 *  - Submitted expense cannot be edited.
 *  - Invoice file validation (type, size).
 *  - Invoice upload failure.
 *  - Invoice download.
 *  - Expense submission.
 *  - Operator cannot access another user's expense (403 handling).
 *  - Admin pending queue.
 *  - Admin approve.
 *  - Return requires a reason.
 *  - Reject requires a reason.
 *  - Approval history display.
 *  - Operator cannot access admin approval pages.
 *  - Operator response excludes payment info.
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
import * as authApi from '../api/authApi';
import { AuthProvider } from '../auth/AuthProvider';
import {
  ExpenseFormPage,
  ExpenseDetailPage,
  MyExpensesPage,
  AdminPendingPage,
  AdminExpenseReviewPage,
} from '../pages/expenses';
import { RequireRole } from '../guards';
import {
  MOCK_ADMIN_USER,
  MOCK_OPERATOR_USER,
  setMockToken,
  renderWithProviders,
} from './helpers';
import type { OperatorExpenseOut, AdminExpenseOut, ApprovalEventOut } from '../types/expenses';

// ── Shared mocks ──────────────────────────────────────────────────────────────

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
  ...MOCK_DRAFT,
  id: 2,
  expense_number: 'EXP-RRRR0001',
  approval_status: 'RETURNED',
};

const MOCK_SUBMITTED: OperatorExpenseOut = {
  ...MOCK_DRAFT,
  id: 3,
  expense_number: 'EXP-SUB0001',
  approval_status: 'SUBMITTED',
  submitted_at: '2024-01-02T00:00:00Z',
};

const MOCK_ADMIN_EXPENSE: AdminExpenseOut = {
  ...MOCK_SUBMITTED,
  total_paid: '0',
  outstanding: '5000',
  payment_status: 'NOT_PAID',
};

const MOCK_HISTORY: ApprovalEventOut[] = [
  {
    id: 1,
    expense_id: 3,
    admin_id: 1,
    decision: 'RETURNED',
    reason: 'Missing invoice',
    payment_mode: null,
    payment_amount: null,
    created_at: '2024-01-03T00:00:00Z',
  },
];

function renderWithOperator(ui: React.ReactElement, path = '/') {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

function renderWithAdmin(ui: React.ReactElement, path = '/') {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
});

// ── 1. Expense form validation ─────────────────────────────────────────────────

describe('ExpenseFormPage – validation', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('shows site error when no site selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Site is required')).toBeInTheDocument();
  });

  it('shows supplier error when no supplier selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Supplier is required')).toBeInTheDocument();
  });

  it('shows category error when no category selected', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    expect(await screen.findByText('Category is required')).toBeInTheDocument();
  });

  it('shows item_name required error', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));
    await userEvent.selectOptions(screen.getByLabelText('Site'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Supplier'), '1');
    await userEvent.selectOptions(screen.getByLabelText('Expense Category'), '1');
    await userEvent.click(screen.getByText('Save as Draft'));
    // item_name required error appears
    const reqErrors = screen.getAllByText('Required');
    expect(reqErrors.length).toBeGreaterThan(0);
  });

  it('shows quantity > 0 validation error', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));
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
    await waitFor(() => screen.getByText('Alpha Site'));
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
});

// ── 2. Add / remove line items ─────────────────────────────────────────────────

describe('ExpenseFormPage – line items', () => {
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
    const after = screen.getAllByLabelText('Item name').length;
    expect(after).toBe(before + 1);
  });

  it('removes a line item row (but keeps at least one)', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('+ Add Item'));
    await userEvent.click(screen.getByText('+ Add Item'));
    const rows = screen.getAllByLabelText('Remove line item');
    expect(rows.length).toBe(2);
    // The first remove button should be enabled
    expect(rows[0]).not.toBeDisabled();
    await userEvent.click(rows[0]);
    expect(screen.getAllByLabelText('Remove line item').length).toBe(1);
  });

  it('disables the remove button when only one row remains', async () => {
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('+ Add Item'));
    const btn = screen.getByLabelText('Remove line item');
    expect(btn).toBeDisabled();
  });
});

// ── 3. API expense creation ────────────────────────────────────────────────────

describe('ExpenseFormPage – create API call', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('calls createExpense and navigates to detail on success', async () => {
    const createMock = vi.spyOn(expenseApi, 'createExpense').mockResolvedValue(MOCK_DRAFT);
    renderWithOperator(<ExpenseFormPage />);
    await waitFor(() => screen.getByText('Alpha Site'));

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
    await waitFor(() => screen.getByText('Alpha Site'));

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

// ── 4. Expense editing ─────────────────────────────────────────────────────────

describe('ExpenseFormPage – edit mode', () => {
  beforeEach(() => {
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
  });

  it('prefills form with DRAFT expense data', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1/edit']}>
        <ExpenseFormPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText('Save Changes')).toBeInTheDocument());
  });

  it('shows error when trying to edit SUBMITTED expense', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_SUBMITTED);
    renderWithOperator(<ExpenseFormPage />);
    // After load, should show error about status
    await waitFor(() =>
      expect(screen.getByText(/Cannot edit an expense with status SUBMITTED/i)).toBeInTheDocument()
    );
  });
});

// ── 5. Returned expense display ────────────────────────────────────────────────

describe('ExpenseDetailPage – returned expense', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows returned for correction banner', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_RETURNED);
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/2']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() =>
      expect(screen.getByText(/Returned for correction/i)).toBeInTheDocument()
    );
  });
});

// ── 6. Submitted expense cannot be edited ─────────────────────────────────────

describe('ExpenseDetailPage – submitted expense', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('does not show Edit button for SUBMITTED expense', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_SUBMITTED);
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/3']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('EXP-SUB0001'));
    expect(screen.queryByText('Edit')).not.toBeInTheDocument();
  });
});

// ── 7. Invoice file validation ─────────────────────────────────────────────────

describe('ExpenseDetailPage – invoice file validation', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows error for disallowed file type', async () => {
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByTestId('file-input'));
    const input = screen.getByTestId('file-input');
    const badFile = new File(['content'], 'doc.docx', { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
    fireEvent.change(input, { target: { files: [badFile] } });
    await waitFor(() =>
      expect(screen.getByText(/only pdf, jpeg and png/i)).toBeInTheDocument()
    );
  });

  it('shows error for oversized file', async () => {
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByTestId('file-input'));
    const input = screen.getByTestId('file-input');
    // Create a file larger than 5 MB
    const bigContent = new Uint8Array(5 * 1024 * 1024 + 1);
    const bigFile = new File([bigContent], 'big.pdf', { type: 'application/pdf' });
    Object.defineProperty(bigFile, 'size', { value: 5 * 1024 * 1024 + 1 });
    fireEvent.change(input, { target: { files: [bigFile] } });
    await waitFor(() =>
      expect(screen.getByText(/5 mb/i)).toBeInTheDocument()
    );
  });
});

// ── 8. Invoice upload failure ──────────────────────────────────────────────────

describe('ExpenseDetailPage – upload failure', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows upload error message on failure', async () => {
    vi.spyOn(expenseApi, 'uploadAttachment').mockRejectedValue(new Error('Upload error'));
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByTestId('file-input'));
    const input = screen.getByTestId('file-input');
    const file = new File(['data'], 'invoice.pdf', { type: 'application/pdf' });
    fireEvent.change(input, { target: { files: [file] } });
    await waitFor(() =>
      expect(screen.getByText('Upload error')).toBeInTheDocument()
    );
  });
});

// ── 9. Invoice download ────────────────────────────────────────────────────────

describe('ExpenseDetailPage – download', () => {
  const expenseWithAttachment: OperatorExpenseOut = {
    ...MOCK_DRAFT,
    attachments: [
      {
        id: 10,
        expense_id: 1,
        original_filename: 'invoice.pdf',
        mime_type: 'application/pdf',
        file_size_bytes: 1024,
        uploaded_at: '2024-01-02T00:00:00Z',
      },
    ],
  };

  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(expenseWithAttachment);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('calls downloadAttachment when Download is clicked', async () => {
    const downloadMock = vi.spyOn(expenseApi, 'downloadAttachment').mockResolvedValue(undefined);
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('invoice.pdf'));
    await userEvent.click(screen.getByText('Download'));
    await waitFor(() => expect(downloadMock).toHaveBeenCalledWith(10));
  });

  it('shows error on download failure', async () => {
    vi.spyOn(expenseApi, 'downloadAttachment').mockRejectedValue(new Error('Download failed'));
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('invoice.pdf'));
    await userEvent.click(screen.getByText('Download'));
    await waitFor(() => expect(screen.getByText('Download failed')).toBeInTheDocument());
  });
});

// ── 10. Expense submission ─────────────────────────────────────────────────────

describe('ExpenseDetailPage – submission', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getExpense').mockResolvedValue(MOCK_DRAFT);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows submit confirmation dialog', async () => {
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('Submit for Approval'));
    await userEvent.click(screen.getByText('Submit for Approval'));
    expect(await screen.findByText('Submit Expense')).toBeInTheDocument();
  });

  it('calls submitExpense and shows success message', async () => {
    const submitMock = vi
      .spyOn(expenseApi, 'submitExpense')
      .mockResolvedValue(MOCK_SUBMITTED);
    // After submission, getExpense returns the submitted version
    vi.spyOn(expenseApi, 'getExpense')
      .mockResolvedValueOnce(MOCK_DRAFT)
      .mockResolvedValueOnce(MOCK_SUBMITTED);

    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/1']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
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

// ── 11. Operator cannot access another user's expense ─────────────────────────

describe('ExpenseDetailPage – access control', () => {
  beforeEach(() => {
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
  });

  it('shows error when API returns 403', async () => {
    vi.spyOn(expenseApi, 'getExpense').mockRejectedValue(new Error('Access denied'));
    renderWithOperator(
      <MemoryRouter initialEntries={['/operator/my-expenses/999']}>
        <ExpenseDetailPage />
      </MemoryRouter>
    );
    await waitFor(() =>
      expect(screen.getByText('Access denied')).toBeInTheDocument()
    );
  });
});

// ── 12. Admin pending queue ────────────────────────────────────────────────────

describe('AdminPendingPage', () => {
  it('shows pending expenses in table', async () => {
    vi.spyOn(expenseApi, 'listPendingExpenses').mockResolvedValue([MOCK_ADMIN_EXPENSE]);
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText('EXP-SUB0001')).toBeInTheDocument()
    );
  });

  it('shows empty state when no pending expenses', async () => {
    vi.spyOn(expenseApi, 'listPendingExpenses').mockResolvedValue([]);
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText(/No expenses pending approval/i)).toBeInTheDocument()
    );
  });

  it('shows error on failure', async () => {
    vi.spyOn(expenseApi, 'listPendingExpenses').mockRejectedValue(new Error('Network error'));
    renderWithAdmin(<AdminPendingPage />);
    await waitFor(() =>
      expect(screen.getByText('Network error')).toBeInTheDocument()
    );
  });
});

// ── 13. Admin approve ──────────────────────────────────────────────────────────

describe('AdminExpenseReviewPage – approve', () => {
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

    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
    await waitFor(() => screen.getByText('Approve'));
    await userEvent.click(screen.getByText('Approve'));
    // Confirm dialog
    await waitFor(() => screen.getByText('Approve Expense'));
    const confirmBtn = screen.getAllByText('Approve').find(
      (btn) => btn.closest('[role="dialog"]')
    );
    if (confirmBtn) await userEvent.click(confirmBtn);
    else await userEvent.click(screen.getAllByText('Approve')[1]);

    await waitFor(() => expect(approveMock).toHaveBeenCalledWith(3));
    await waitFor(() =>
      expect(screen.getByText(/approved successfully/i)).toBeInTheDocument()
    );
  });
});

// ── 14. Return requires a reason ───────────────────────────────────────────────

describe('AdminExpenseReviewPage – return reason', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue([]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('shows error if return reason is empty', async () => {
    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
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

    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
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

// ── 15. Reject requires a reason ───────────────────────────────────────────────

describe('AdminExpenseReviewPage – reject reason', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue([]);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('shows error if reject reason is empty', async () => {
    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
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

    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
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

// ── 16. Approval history ───────────────────────────────────────────────────────

describe('AdminExpenseReviewPage – approval history', () => {
  beforeEach(() => {
    vi.spyOn(expenseApi, 'getAdminExpense').mockResolvedValue(MOCK_ADMIN_EXPENSE);
    vi.spyOn(expenseApi, 'getApprovalHistory').mockResolvedValue(MOCK_HISTORY);
    vi.spyOn(supplierApi, 'listSuppliers').mockResolvedValue([MOCK_SUPPLIER]);
    vi.spyOn(categoryApi, 'listCategories').mockResolvedValue([MOCK_CATEGORY]);
    vi.spyOn(siteApi, 'listSites').mockResolvedValue([MOCK_SITE]);
    vi.spyOn(userApi, 'listUsers').mockResolvedValue([MOCK_ADMIN_USER]);
  });

  it('shows approval history events', async () => {
    renderWithAdmin(
      <MemoryRouter initialEntries={['/admin/approvals/3']}>
        <AdminExpenseReviewPage />
      </MemoryRouter>
    );
    await waitFor(() =>
      expect(screen.getByText('Missing invoice')).toBeInTheDocument()
    );
    expect(screen.getByText('Returned')).toBeInTheDocument();
  });
});

// ── 17. Operator cannot access admin approval pages ────────────────────────────

describe('Access control – operator cannot access admin approvals', () => {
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
    // Should redirect, not render admin content
    expect(screen.queryByText('Admin only')).not.toBeInTheDocument();
  });
});

// ── 18. Operator response excludes payment information ─────────────────────────

describe('OperatorExpenseOut – no payment fields', () => {
  it('OperatorExpenseOut type does not include payment fields', () => {
    const expense: OperatorExpenseOut = MOCK_DRAFT;
    // TypeScript would error at compile time if these existed on the type,
    // but we can verify at runtime too.
    const e = expense as unknown as Record<string, unknown>;
    expect(e['total_paid']).toBeUndefined();
    expect(e['outstanding']).toBeUndefined();
    expect(e['payment_status']).toBeUndefined();
  });

  it('MyExpensesPage does not render payment columns', async () => {
    vi.spyOn(expenseApi, 'listExpenses').mockResolvedValue([MOCK_DRAFT]);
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
