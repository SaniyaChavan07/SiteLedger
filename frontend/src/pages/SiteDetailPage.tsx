import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  Card,
  ConfirmDialog,
  DataTable,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
  StatCard,
} from '../components';
import type { Column } from '../components';
import { getSite, getSiteFinancialSummary, listSiteExpenses, deactivateSite } from '../api/siteApi';
import { listPayments, downloadExpenseInvoice, downloadPaymentReceipt } from '../api/expenseApi';
import type { SiteOut, SiteFinancialSummaryOut } from '../types/models';
import type { AdminExpenseOut, PaymentOut } from '../types/expenses';
import { formatDate, formatINR } from '../types/models';
import { formatCurrency } from '../utils/currency';
import { SiteFormModal } from './SiteFormModal';
import { AddExpenseModal } from './expenses/AddExpenseModal';
import { RecordPaymentModal } from './expenses/RecordPaymentModal';
import './ManagementPage.css';
import './SiteDetailPage.css';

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
  const [deactivateOpen, setDeactivateOpen] = useState(false);
  const [deactivating, setDeactivating] = useState(false);
  const [addExpenseOpen, setAddExpenseOpen] = useState(false);
  const [paymentExpense, setPaymentExpense] = useState<AdminExpenseOut | null>(null);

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

  useEffect(() => { void loadAll(); }, [loadAll]);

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

  async function handleDeactivate() {
    setDeactivating(true);
    try {
      await deactivateSite(numericId);
      setDeactivateOpen(false);
      navigate('/admin/sites');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Deactivation failed');
      setDeactivateOpen(false);
    } finally {
      setDeactivating(false);
    }
  }

  const expenseColumns: Column<AdminExpenseOut>[] = [
    { key: 'number', header: 'Expense #', render: (r) => <code style={{ fontSize: '0.8rem' }}>{r.expense_number}</code> },
    { key: 'date', header: 'Date', render: (r) => formatDate(r.created_at) },
    { key: 'amount', header: 'Amount', render: (r) => formatCurrency(r.total_amount) },
    { key: 'paid', header: 'Paid', render: (r) => formatCurrency(r.total_paid) },
    { key: 'outstanding', header: 'Outstanding', render: (r) => (
      <span style={{ color: Number(r.outstanding) > 0 ? 'var(--color-rejected)' : 'var(--color-approved)' }}>
        {formatCurrency(r.outstanding)}
      </span>
    )},
    { key: 'status', header: 'Payment', render: (r) => (
      <span className={`payment-status payment-status--${r.payment_status.toLowerCase()}`}>
        {r.payment_status.replace('_', ' ')}
      </span>
    )},
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
          <Button size='sm' variant='secondary' onClick={() => setPaymentExpense(r)}>Pay</Button>
          <Button size='sm' variant='ghost' onClick={() => void downloadExpenseInvoice(r.id)}>Invoice</Button>
          <Button size='sm' variant='ghost' onClick={() => void togglePayments(r)}>
            {expandedExpenseId === r.id ? 'Hide' : 'Payments'}
          </Button>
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

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={site?.name ?? 'Site'}
        subtitle={`${site?.site_code ?? ''} · ${site?.is_active ? 'Active' : 'Inactive'}`}
        actions={
          <>
            <Button variant='secondary' onClick={() => setEditSiteOpen(true)}>Edit Site</Button>
            <Button variant='danger' onClick={() => setDeactivateOpen(true)} disabled={!site?.is_active}>
              Deactivate
            </Button>
          </>
        }
      />

      {error && <ErrorBanner message={error} />}

      {/* Site Information */}
      <Card>
        <div className='site-info-grid'>
          <div className='site-info-item'><span>Site Code</span><strong>{site?.site_code}</strong></div>
          <div className='site-info-item'><span>Site Type</span><strong>{site?.site_type_id}</strong></div>
          <div className='site-info-item'><span>Status</span>
            <strong className={site?.is_active ? 'text-active' : 'text-inactive'}>
              {site?.is_active ? 'Active' : 'Inactive'}
            </strong>
          </div>
          <div className='site-info-item'><span>Client / Owner</span><strong>{site?.client_name ?? '—'}</strong></div>
          <div className='site-info-item'><span>Address</span><strong>{site?.address ?? '—'}</strong></div>
          <div className='site-info-item'><span>City</span><strong>{site?.city ?? '—'}</strong></div>
          <div className='site-info-item'><span>State</span><strong>{site?.state ?? '—'}</strong></div>
          <div className='site-info-item'><span>PIN Code</span><strong>{site?.pin_code ?? '—'}</strong></div>
          <div className='site-info-item'><span>Start Date</span>
            <strong>{site?.start_date ? new Date(`${site.start_date}T00:00:00`).toLocaleDateString('en-IN') : '—'}</strong>
          </div>
          <div className='site-info-item'><span>Expected Completion</span>
            <strong>{site?.expected_completion_date ? new Date(`${site.expected_completion_date}T00:00:00`).toLocaleDateString('en-IN') : '—'}</strong>
          </div>
          {site?.description && (
            <div className='site-info-item site-info-item--full'><span>Description</span><strong>{site.description}</strong></div>
          )}
        </div>
      </Card>

      {/* Financial Overview */}
      {financial && (
        <div>
          <h3 style={{ marginBottom: 'var(--space-4)', fontSize: 'var(--text-base)', fontWeight: 'var(--fw-semibold)' }}>
            Financial Overview
          </h3>
          <div className='mgmt-stats'>
            <StatCard label='Site Budget' value={formatINR(financial.budget)} />
            <StatCard label='Total Expenses' value={formatCurrency(financial.total_expenses)} />
            <StatCard label='Total Paid' value={formatCurrency(financial.total_paid)} accent='success' />
            <StatCard label='Outstanding' value={formatCurrency(financial.outstanding)} accent={Number(financial.outstanding) > 0 ? 'danger' : 'default'} />
            <StatCard label='Remaining Budget' value={formatCurrency(financial.remaining_budget)} accent={financial.is_over_budget ? 'danger' : 'default'} />
            <StatCard label='Expense Count' value={financial.total_expense_records} />
          </div>

          {budget > 0 && (
            <div style={{ marginTop: 'var(--space-4)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6, fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
                <span>Budget Utilization</span>
                <span>{utilization.toFixed(1)}%</span>
              </div>
              <div className='budget-bar'>
                <span style={{ width: `${Math.min(utilization, 100)}%`, background: financial.is_over_budget ? 'var(--color-rejected)' : '#11b99a' }} />
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 4, fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                <span>{formatCurrency(financial.total_expenses)} spent</span>
                <span>{formatINR(financial.budget)} budget</span>
              </div>
              {financial.is_over_budget && (
                <p style={{ color: 'var(--color-rejected)', fontWeight: 'var(--fw-bold)', marginTop: 6, fontSize: 'var(--text-sm)' }}>
                  ⚠ Over budget by {formatCurrency(financial.over_budget_amount)}
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {/* Expense Table */}
      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>Expenses</h3>
          <Button size='sm' onClick={() => setAddExpenseOpen(true)}>+ Add Expense</Button>
        </div>

        <DataTable
          columns={expenseColumns}
          rows={expenseHistory?.items ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No expenses recorded for this site.'
        />

        {/* Inline payment history rows */}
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
                        <th>Receipt #</th>
                        <th>Date</th>
                        <th>Amount</th>
                        <th>Method</th>
                        <th>Reference</th>
                        <th>Notes</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {(paymentsMap[expense.id] ?? []).map((p) => (
                        <tr key={p.id}>
                          <td><code>RCP-{String(p.id).padStart(6, '0')}</code></td>
                          <td>{new Date(`${p.payment_date}T00:00:00`).toLocaleDateString('en-IN')}</td>
                          <td><strong>{formatCurrency(p.amount)}</strong></td>
                          <td>{p.payment_mode}</td>
                          <td>{p.reference_number ?? '—'}</td>
                          <td>{p.remarks ?? '—'}</td>
                          <td>
                            <Button size='sm' variant='ghost' onClick={() => void downloadPaymentReceipt(expense.id, p.id)}>
                              Receipt
                            </Button>
                          </td>
                        </tr>
                      ))}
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
            // Refresh payments for this expense if expanded
            if (expandedExpenseId === paymentExpense.id) {
              const payments = await listPayments(paymentExpense.id);
              setPaymentsMap((m) => ({ ...m, [paymentExpense.id]: payments }));
            }
            await loadAll();
          }}
        />
      )}
      <ConfirmDialog
        open={deactivateOpen}
        onClose={() => setDeactivateOpen(false)}
        onConfirm={handleDeactivate}
        title='Deactivate Site'
        message={`Deactivate ${site?.name ?? 'this site'}? Historical records will be preserved.`}
        confirmLabel='Deactivate'
        confirmVariant='danger'
        loading={deactivating}
      />
    </div>
  );
}
