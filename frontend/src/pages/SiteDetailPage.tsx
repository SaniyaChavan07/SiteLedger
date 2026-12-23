import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  Card,
  DataTable,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
  StatCard,
} from '../components';
import type { Column } from '../components';
import { getSite, getSiteFinancialSummary, listSiteExpenses, deactivateSite, activateSite } from '../api/siteApi';
import { listPayments, downloadExpenseInvoice, downloadPaymentReceipt, updateExpense, deleteExpense } from '../api/expenseApi';
import { getBudget, createBudget, updateBudget } from '../api/budgetApi';
import { listSuppliers } from '../api/supplierApi';
import { listCategories } from '../api/categoryApi';
import { useSiteTypes } from '../hooks/useSiteTypes';
import type { SiteOut, SiteFinancialSummaryOut } from '../types/models';
import type { AdminExpenseOut, PaymentOut } from '../types/expenses';
import { formatINR } from '../types/models';
import { SiteFormModal } from './SiteFormModal';
import { AddExpenseModal } from './expenses/AddExpenseModal';
import { RecordPaymentModal } from './expenses/RecordPaymentModal';
import './ManagementPage.css';
import './SiteDetailPage.css';

function formatDisplayDate(dateStr: string | null | undefined): string {
  if (!dateStr) return '-';
  try {
    const d = new Date(`${dateStr}T00:00:00`);
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' }).replace(/ /g, '-');
  } catch {
    return dateStr;
  }
}

export function SiteDetailPage() {
  const { siteId } = useParams<{ siteId: string }>();
  const numericId = Number(siteId);
  const navigate = useNavigate();

  const [site, setSite] = useState<SiteOut | null>(null);
  const [financial, setFinancial] = useState<SiteFinancialSummaryOut | null>(null);
  const [expensePage, setExpensePage] = useState(1);
  const [expensePageSize] = useState(10);
  const [expenseHistory, setExpenseHistory] = useState<{
    items: AdminExpenseOut[]; total: number; page: number; page_size: number; total_pages: number;
  } | null>(null);
  const [expandedExpenseId, setExpandedExpenseId] = useState<number | null>(null);
  const [paymentsMap, setPaymentsMap] = useState<Record<number, PaymentOut[]>>({});
  const [loadingPayments, setLoadingPayments] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const loadRef = useRef(0);

  const [editSiteOpen, setEditSiteOpen] = useState(false);
  const [toggleConfirmOpen, setToggleConfirmOpen] = useState(false);
  const [toggling, setToggling] = useState(false);
  const [addExpenseOpen, setAddExpenseOpen] = useState(false);
  const [paymentExpense, setPaymentExpense] = useState<AdminExpenseOut | null>(null);

  // Edit Budget state
  const [editBudgetOpen, setEditBudgetOpen] = useState(false);
  const [budgetInput, setBudgetInput] = useState('');
  const [budgetError, setBudgetError] = useState('');
  const [savingBudget, setSavingBudget] = useState(false);
  const [budgetSuccess, setBudgetSuccess] = useState('');

  // Edit Expense state
  const [editExpense, setEditExpense] = useState<AdminExpenseOut | null>(null);
  const [editExpenseError, setEditExpenseError] = useState('');
  const [savingExpense, setSavingExpense] = useState(false);

  const { data: siteTypes } = useSiteTypes();

  function getSiteTypeName(id: number): string {
    if (siteTypes) {
      const found = siteTypes.find((t) => t.id === id);
      if (found) return found.name;
    }
    return 'Type ' + id;
  }

  const loadAll = useCallback(async () => {
    const id = ++loadRef.current;
    setLoading(true);
    setError(null);
    try {
      const [siteData, financialData, expenseData] = await Promise.all([
        getSite(numericId),
        getSiteFinancialSummary(numericId),
        listSiteExpenses(numericId, { page: expensePage, page_size: expensePageSize }),
      ]);
      if (id !== loadRef.current) return;
      setSite(siteData);
      setFinancial(financialData);
      setExpenseHistory(expenseData);
    } catch (err) {
      if (id !== loadRef.current) return;
      setError(err instanceof Error ? err.message : 'Failed to load site');
    } finally {
      if (id === loadRef.current) setLoading(false);
    }
  }, [numericId, expensePage, expensePageSize]);

  useEffect(() => {
    let active = true;

    Promise.all([
      getSite(numericId),
      getSiteFinancialSummary(numericId),
      listSiteExpenses(numericId, { page: expensePage, page_size: expensePageSize }),
    ]).then(([siteData, financialData, expenseData]) => {
      if (!active) return;
      setSite(siteData);
      setFinancial(financialData);
      setExpenseHistory(expenseData);
      setLoading(false);
    }).catch((err) => {
      if (!active) return;
      setError(err instanceof Error ? err.message : 'Failed to load site');
      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, [numericId, expensePage, expensePageSize]);

  async function togglePayments(expense: AdminExpenseOut) {
    if (expandedExpenseId === expense.id) {
      setExpandedExpenseId(null);
      return;
    }
    setExpandedExpenseId(expense.id);
    if (paymentsMap[expense.id]) return;
    setLoadingPayments((p) => ({ ...p, [expense.id]: true }));
    try {
      const payments = await listPayments(expense.id);
      setPaymentsMap((m) => ({ ...m, [expense.id]: payments }));
    } catch {
      setPaymentsMap((m) => ({ ...m, [expense.id]: [] }));
    } finally {
      setLoadingPayments((p) => ({ ...p, [expense.id]: false }));
    }
  }

  async function handleToggleActive() {
    if (!site) return;
    setToggling(true);
    try {
      if (site.is_active) {
        await deactivateSite(numericId);
      } else {
        await activateSite(numericId);
      }
      setToggleConfirmOpen(false);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
      setToggleConfirmOpen(false);
    } finally {
      setToggling(false);
    }
  }

  async function handleSaveBudget() {
    setBudgetError('');
    setBudgetSuccess('');
    const val = Number(budgetInput);
    if (!budgetInput.trim() || isNaN(val) || val < 0) {
      setBudgetError('Enter a valid non-negative amount');
      return;
    }
    setSavingBudget(true);
    try {
      const existing = await getBudget(numericId);
      if (existing) {
        await updateBudget(numericId, { approved_amount: String(val) });
      } else {
        await createBudget(numericId, { approved_amount: String(val) });
      }
      setBudgetSuccess('Budget updated successfully');
      setEditBudgetOpen(false);
      await loadAll();
    } catch (err) {
      setBudgetError(err instanceof Error ? err.message : 'Failed to save budget');
    } finally {
      setSavingBudget(false);
    }
  }

  function openEditBudget() {
    setBudgetInput(financial ? String(Number(financial.budget)) : '0');
    setBudgetError('');
    setBudgetSuccess('');
    setEditBudgetOpen(true);
  }

  function canEditExpense(expense: AdminExpenseOut): boolean {
    return expense.payment_status !== 'PAID';
  }

  async function handleSaveExpense(
    expense: AdminExpenseOut,
    details: { supplier_id: number; category_id: number; invoice_date: string | null },
    newItems: { item_name: string; unit: string; quantity: string; unit_price: string }[],
  ) {
    setEditExpenseError('');
    setSavingExpense(true);
    try {
      await updateExpense(expense.id, { ...details, invoice_date: details.invoice_date, items: newItems });
      setEditExpense(null);
      await loadAll();
    } catch (err) {
      setEditExpenseError(err instanceof Error ? err.message : 'Failed to update expense');
    } finally {
      setSavingExpense(false);
    }
  }

  async function handleDeleteExpense(expense: AdminExpenseOut) {
    if (!window.confirm(`Delete expense ${expense.expense_number}? This also removes its payments.`)) return;
    try {
      await deleteExpense(expense.id);
      await loadAll();
    } catch (err) {
      setEditExpenseError(err instanceof Error ? err.message : 'Failed to delete expense');
    }
  }

  const expenseColumns: Column<AdminExpenseOut>[] = [
    { key: 'number', header: 'Expense #', render: (r) => <code style={{ fontSize: '0.8rem' }}>{r.expense_number}</code> },
    { key: 'date', header: 'Date', render: (r) => formatDisplayDate(r.invoice_date ?? r.created_at.slice(0, 10)) },
    { key: 'supplier', header: 'Supplier', render: (r) => r.supplier_name ?? '—' },
    { key: 'category', header: 'Category', render: (r) => r.category_name ?? '—' },
    { key: 'amount', header: 'Amount', render: (r) => formatINR(r.total_amount) },
    { key: 'paid', header: 'Paid', render: (r) => formatINR(r.total_paid) },
    
    {
      key: 'status', header: 'Payment', render: (r) => (
        <span className={`payment-status payment-status--${r.payment_status.toLowerCase()}`}>
          {r.payment_status.replace('_', ' ')}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Button
            size='sm'
            variant='secondary'
            onClick={() => setPaymentExpense(r)}
            disabled={r.payment_status === 'PAID'}
            title={r.payment_status === 'PAID' ? 'Fully paid' : 'Record payment'}
          >
            Pay
          </Button>
          {canEditExpense(r) ? (
            <Button size='sm' variant='ghost' onClick={() => { setEditExpense(r); setEditExpenseError(''); }}>Edit</Button>
          ) : (
            <Button size='sm' variant='ghost' disabled title='Fully paid expenses cannot be edited'>Edit</Button>
          )}
          <Button size='sm' variant='ghost' onClick={() => void downloadExpenseInvoice(r.id)}>Invoice</Button>
          <Button size='sm' variant='ghost' onClick={() => void togglePayments(r)}>
            {expandedExpenseId === r.id ? 'Hide' : 'Payments'}
          </Button>
          <Button size='sm' variant='ghost' onClick={() => void handleDeleteExpense(r)}>Delete</Button>
        </div>
      ),
    },
  ];

  if (loading && !site) {
    return <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}><Spinner size={40} /></div>;
  }
  if (error && !site) {
    return <ErrorBanner message={error} onRetry={loadAll} />;
  }

  const budget = Number(financial?.budget ?? 0);
  const utilization = Number(financial?.budget_utilization ?? 0);
  const isOverBudget = financial?.is_over_budget ?? false;

  const addressParts = [site?.address, site?.city, site?.state, site?.pin_code].filter(Boolean);
  const fullAddress = addressParts.join(', ') || '-';

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={site?.name ?? 'Site'}
        subtitle={`${site?.site_code ?? ''} · ${site?.is_active ? 'Active' : 'Inactive'}`}
        actions={
          <>
            <Button variant='ghost' onClick={() => navigate(-1)}>← Back</Button>
            <Button variant='secondary' onClick={() => setEditSiteOpen(true)}>Edit Site</Button>
            <Button
              variant={site?.is_active ? 'danger' : 'primary'}
              onClick={() => setToggleConfirmOpen(true)}
            >
              {site?.is_active ? 'Deactivate' : 'Activate'}
            </Button>
          </>
        }
      />

      {error && <ErrorBanner message={error} />}
      {budgetSuccess && (
        <div style={{ background: 'var(--color-approved-bg)', color: 'var(--color-approved)', padding: 'var(--space-3) var(--space-5)', borderRadius: 'var(--radius-md)', marginBottom: 'var(--space-4)', fontSize: 'var(--text-sm)' }}>
          {budgetSuccess}
        </div>
      )}

      {/* Site Information */}
      <Card>
        <div className='site-info-grid'>
          <div className='site-info-item'>
            <span>Site Code</span>
            <strong>{site?.site_code}</strong>
          </div>
          <div className='site-info-item'>
            <span>Site Type</span>
            <strong>{site ? getSiteTypeName(site.site_type_id) : '-'}</strong>
          </div>
          <div className='site-info-item'>
            <span>Status</span>
            <strong className={site?.is_active ? 'text-active' : 'text-inactive'}>
              {site?.is_active ? 'Active' : 'Inactive'}
            </strong>
          </div>
          <div className='site-info-item'>
            <span>Client / Owner</span>
            <strong>{site?.client_name ?? '-'}</strong>
          </div>
          <div className='site-info-item'>
            <span>Address</span>
            <strong>{fullAddress}</strong>
          </div>
          <div className='site-info-item'>
            <span>Start Date</span>
            <strong>{formatDisplayDate(site?.start_date)}</strong>
          </div>
          <div className='site-info-item'>
            <span>Expected Completion</span>
            <strong>{formatDisplayDate(site?.expected_completion_date)}</strong>
          </div>
          {site?.description && (
            <div className='site-info-item'>
              <span>Description</span>
              <strong>{site.description}</strong>
            </div>
          )}
        </div>
      </Card>

      {/* Financial Overview */}
      {financial && (
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', marginBottom: 'var(--space-4)' }}>
            <h3 className='section-heading' style={{ margin: 0 }}>Financial Overview</h3>
            <Button size='sm' variant='secondary' onClick={openEditBudget}>Edit Budget</Button>
          </div>
          <div className='mgmt-stats'>
            <StatCard label='Site Budget' value={formatINR(financial.budget)} />
            <StatCard label='Total Expenses' value={formatINR(financial.total_expenses)} />
            <StatCard label='Total Paid' value={formatINR(financial.total_paid)} accent='success'/>
            <StatCard
              label='Outstanding'
              value={formatINR(financial.outstanding)}
              accent={Number(financial.outstanding) > 0 ? 'danger' : 'default'}
            />
            {isOverBudget ? (
              <StatCard
                label='Over Budget By'
                value={formatINR(financial.over_budget_amount)}
                accent='danger'
              />
            ) : (
              <StatCard
                label='Remaining Budget'
                value={formatINR(financial.remaining_budget)}
                accent='default'
              />
            )}
          </div>

          {budget > 0 && (
            <div className='budget-section'>
              <div className='budget-section__labels'>
                <span>Budget Utilization</span>
                <span>{Math.round(utilization)}%</span>
              </div>
              <div className='budget-bar'>
                <span style={{
                  width: `${Math.min(utilization, 100)}%`,
                  background: isOverBudget ? 'var(--color-rejected)' : '#11b99a',
                }} />
              </div>
              <div className='budget-section__sub'>
                <span>{formatINR(financial.total_expenses)} spent</span>
                <span>{formatINR(financial.budget)} budget</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Expense Table */}
      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>Expenses</h3>
          <Button
            size='sm'
            onClick={() => setAddExpenseOpen(true)}
            disabled={!site?.is_active}
            title={!site?.is_active ? 'Site is inactive' : undefined}
          >
            + Add Expense
          </Button>
        </div>

        <DataTable
          columns={expenseColumns}
          rows={expenseHistory?.items ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No expenses recorded for this site.'
        />

        {/* Inline payment history */}
        {expenseHistory?.items.map((expense) =>
          expandedExpenseId === expense.id ? (
            <div key={`payments-${expense.id}`} className='payment-history-panel'>
              <div className='payment-history-panel__header'>
                <strong>Payment History — {expense.expense_number}</strong>
              </div>
              {loadingPayments[expense.id] ? (
                <div style={{ padding: 'var(--space-4)' }}><Spinner size={20} /></div>
              ) : (paymentsMap[expense.id] ?? []).length === 0 ? (
                <p style={{ padding: 'var(--space-4)', color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>
                  No payments recorded yet.
                </p>
              ) : (
                <div style={{ overflowX: 'auto' }}>
                  <table className='dash-table'>
                    <thead>
                      <tr>
                        <th>Payment ID</th>
                        <th>Date</th>
                        <th>Paid To (Supplier)</th>
                        <th>Amount</th>
                        <th>Method</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {(paymentsMap[expense.id] ?? []).map((p) => {
                        const supplierName = expense.supplier_name ?? '—';
                        return (
                          <tr key={p.id}>
                            <td><code>PAY-{String(p.id).padStart(6, '0')}</code></td>
                            <td>{formatDisplayDate(p.payment_date)}</td>
                            <td>{supplierName}</td>
                            <td><strong>{formatINR(p.amount)}</strong></td>
                            <td>{p.payment_mode}</td>
                            <td>
                              <Button size='sm' variant='ghost' onClick={() => void downloadPaymentReceipt(expense.id, p.id)}>
                                Receipt
                              </Button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : null
        )}

        {expenseHistory && (
          <Pagination
            page={expenseHistory.page}
            pageSize={expenseHistory.page_size}
            total={expenseHistory.total}
            totalPages={expenseHistory.total_pages}
            onPageChange={setExpensePage}
            onPageSizeChange={() => undefined}
          />
        )}
      </div>

      {/* Modals */}
      {editSiteOpen && site && (
        <SiteFormModal
          mode='edit'
          site={site}
          onClose={() => setEditSiteOpen(false)}
          onSuccess={async () => { setEditSiteOpen(false); await loadAll(); }}
        />
      )}
      {addExpenseOpen && site && (
        <AddExpenseModal
          site={site}
          onClose={() => setAddExpenseOpen(false)}
          onSuccess={async () => { setAddExpenseOpen(false); await loadAll(); }}
        />
      )}
      {paymentExpense && site && (
        <RecordPaymentModal
          expense={paymentExpense}
          siteName={site.name}
          onClose={() => setPaymentExpense(null)}
          onSuccess={async () => {
            setPaymentExpense(null);
            if (expandedExpenseId === paymentExpense.id) {
              const payments = await listPayments(paymentExpense.id);
              setPaymentsMap((m) => ({ ...m, [paymentExpense.id]: payments }));
            }
            await loadAll();
          }}
        />
      )}

      {/* Edit Budget Modal */}
      {editBudgetOpen && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>Edit Site Budget</h3>
            <p>Enter the approved cost budget for <strong>{site?.name}</strong>.</p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-2)' }}>
              <label style={{ fontSize: 'var(--text-sm)', fontWeight: 'var(--fw-medium)' }}>Budget Amount (₹)</label>
              <input
                className='form-input'
                type='number'
                min='0'
                step='1'
                value={budgetInput}
                onChange={(e) => setBudgetInput(e.target.value)}
                placeholder='Enter budget amount'
                autoFocus
              />
              {budgetError && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{budgetError}</p>}
            </div>
            <div className='sites-dialog__actions'>
              <Button variant='ghost' onClick={() => setEditBudgetOpen(false)} disabled={savingBudget}>Cancel</Button>
              <Button variant='primary' onClick={() => void handleSaveBudget()} disabled={savingBudget}>
                {savingBudget ? 'Saving...' : 'Save Budget'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Edit Expense Modal */}
      {editExpense && (
        <EditExpenseInlineModal
          expense={editExpense}
          error={editExpenseError}
          saving={savingExpense}
          onClose={() => { setEditExpense(null); setEditExpenseError(''); }}
          onSave={(details, items) => void handleSaveExpense(editExpense, details, items)}
        />
      )}

      {/* Activate/Deactivate confirm */}
      {toggleConfirmOpen && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>{site?.is_active ? 'Deactivate' : 'Activate'} Site</h3>
            <p>
              {site?.is_active
                ? `Deactivate "${site?.name}"? Historical records will be preserved.`
                : `Activate "${site?.name}"?`}
            </p>
            <div className='sites-dialog__actions'>
              <Button variant='ghost' onClick={() => setToggleConfirmOpen(false)} disabled={toggling}>Cancel</Button>
              <Button
                variant={site?.is_active ? 'danger' : 'primary'}
                onClick={() => void handleToggleActive()}
                disabled={toggling}
              >
                {toggling ? 'Processing...' : site?.is_active ? 'Deactivate' : 'Activate'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Inline Edit Expense Modal ─────────────────────────────────────────────────

interface EditExpenseItem {
  item_name: string;
  unit: string;
  quantity: string;
  unit_price: string;
}

interface EditExpenseModalProps {
  expense: AdminExpenseOut;
  error: string;
  saving: boolean;
  onClose: () => void;
  onSave: (
    details: { supplier_id: number; category_id: number; invoice_date: string | null },
    items: EditExpenseItem[],
  ) => void;
}

function EditExpenseInlineModal({ expense, error, saving, onClose, onSave }: EditExpenseModalProps) {
  const [suppliers, setSuppliers] = useState<{ id: number; name: string }[]>([]);
  const [categories, setCategories] = useState<{ id: number; name: string }[]>([]);
  const [supplierId, setSupplierId] = useState(String(expense.supplier_id));
  const [categoryId, setCategoryId] = useState(String(expense.category_id));
  const [invoiceDate, setInvoiceDate] = useState(expense.invoice_date ?? expense.created_at.slice(0, 10));
  const [items, setItems] = useState<EditExpenseItem[]>(
    expense.items.map((i) => ({
      item_name: i.item_name,
      unit: i.unit,
      quantity: String(i.quantity),
      unit_price: String(i.unit_price),
    }))
  );
  const [localError, setLocalError] = useState('');

  useEffect(() => {
    void Promise.all([listSuppliers(), listCategories()])
      .then(([supplierRows, categoryRows]) => {
        setSuppliers(supplierRows.map((row) => ({ id: row.id, name: row.name })));
        setCategories(categoryRows.map((row) => ({ id: row.id, name: row.name })));
      })
      .catch(() => setLocalError('Failed to load suppliers and categories'));
  }, []);

  const totalPaid = Number(expense.total_paid);
  const indicativeTotal = items.reduce((sum, item) =>
    sum + (Number(item.quantity) || 0) * (Number(item.unit_price) || 0), 0);

  function validate(): boolean {
    for (const item of items) {
      if (item.quantity && Number(item.quantity) <= 0) { setLocalError('Quantity must be greater than zero'); return false; }
      if (item.unit_price && Number(item.unit_price) < 0) { setLocalError('Rate cannot be negative'); return false; }
    }
    if (indicativeTotal < totalPaid) {
      setLocalError(`Total (${formatINR(indicativeTotal)}) cannot be less than already paid (${formatINR(totalPaid)})`);
      return false;
    }
    setLocalError('');
    return true;
  }

  function updateItem(index: number, field: keyof EditExpenseItem, value: string) {
    setItems(items.map((row, i) => i === index ? { ...row, [field]: value } : row));
  }

  return (
    <div className='sites-dialog-overlay'>
      <div className='sites-dialog' style={{ maxWidth: 700, width: '95vw' }}>
        <h3>Edit Expense — {expense.expense_number}</h3>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 'var(--space-3)', marginBottom: 'var(--space-3)' }}>
          <select className='form-input' value={supplierId} onChange={(e) => setSupplierId(e.target.value)}>
            {suppliers.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}
          </select>
          <select className='form-input' value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
            {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
          </select>
          <input type='date' className='form-input' value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} />
        </div>
        {expense.payment_status === 'PARTIALLY_PAID' && (
          <p style={{ color: 'var(--color-returned)', fontSize: 'var(--text-sm)', background: 'var(--color-returned-bg)', padding: 'var(--space-2) var(--space-3)', borderRadius: 'var(--radius-sm)' }}>
            Partially paid: {formatINR(expense.total_paid)} already recorded. Total cannot be reduced below this amount.
          </p>
        )}
        {(localError || error) && (
          <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{localError || error}</p>
        )}
        <div style={{ overflowX: 'auto' }}>
          {items.map((item, index) => (
            <div key={index} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr auto', gap: 'var(--space-2)', marginBottom: 'var(--space-2)', alignItems: 'center' }}>
              <input className='form-input' placeholder='Item name' value={item.item_name} onChange={(e) => updateItem(index, 'item_name', e.target.value)} />
              <input className='form-input' placeholder='Unit' value={item.unit} onChange={(e) => updateItem(index, 'unit', e.target.value)} />
              <input type='number' className='form-input' placeholder='Qty' min='0' value={item.quantity} onChange={(e) => updateItem(index, 'quantity', e.target.value)} />
              <input type='number' className='form-input' placeholder='Rate' min='0' value={item.unit_price} onChange={(e) => updateItem(index, 'unit_price', e.target.value)} />
              <Button variant='ghost' size='sm' onClick={() => setItems(items.filter((_, i) => i !== index))}>✕</Button>
            </div>
          ))}
          <Button variant='secondary' size='sm' onClick={() => setItems((current) => [...current, { item_name: '', unit: '', quantity: '1', unit_price: '0' }])}>
            + Add Line Item
          </Button>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginTop: 'var(--space-2)' }}>
          <span>Indicative Total: <strong>{formatINR(indicativeTotal)}</strong></span>
          {totalPaid > 0 && <span>Already Paid: <strong style={{ color: 'var(--color-approved)' }}>{formatINR(totalPaid)}</strong></span>}
        </div>
        <div className='sites-dialog__actions'>
          <Button variant='ghost' onClick={onClose} disabled={saving}>Cancel</Button>
          <Button variant='primary' onClick={() => {
            if (validate()) onSave({
              supplier_id: Number(supplierId),
              category_id: Number(categoryId),
              invoice_date: invoiceDate || null,
            }, items.map((item) => ({
              ...item,
              item_name: item.item_name.trim() || 'Other',
              unit: item.unit || '',
              quantity: item.quantity || '1',
              unit_price: item.unit_price || '0',
            })));
          }} disabled={saving}>
            {saving ? 'Saving...' : 'Save Changes'}
          </Button>
        </div>
      </div>
    </div>
  );
}
