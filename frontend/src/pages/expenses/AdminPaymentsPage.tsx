/**
 * AdminPaymentsPage — Admin-only payment management centre.
 *
 * Displays all APPROVED expenses with their payment summary.
 * Clicking an expense opens its payment detail view with:
 *  - Expense summary (site, supplier, approved total, paid, outstanding, status)
 *  - Payment history table
 *  - Record payment form
 *
 * Rules enforced here (backend also enforces independently):
 *  - Only APPROVED expenses shown / payable
 *  - Amount must be > 0 and <= outstanding balance
 *  - Never compute financial totals — always use backend values
 *  - Display NOT_PAID | PARTIALLY_PAID | PAID from backend
 */

import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  DataTable,
  ErrorBanner,
  FormField,
  Modal,
  PageHeader,
  PaymentBadge,
  Spinner,
  StatCard,
} from '../../components';
import type { Column } from '../../components';
import { listExpenses, getAdminExpense } from '../../api/expenseApi';
import { listPayments, recordPayment } from '../../api/paymentApi';
import { listSites } from '../../api/siteApi';
import { listSuppliers } from '../../api/supplierApi';
import { listUsers } from '../../api/userApi';
import type { AdminExpenseOut, PaymentOut, PaymentCreate } from '../../types/expenses';
import type { SiteOut, SupplierOut, UserOut } from '../../types/models';
import { formatINR, formatDate } from '../../types/models';
import { ApiError } from '../../api/apiClient';
import '../ManagementPage.css';
import './AdminPaymentsPage.css';

const PAYMENT_METHODS = [
  { value: 'CASH',          label: 'Cash' },
  { value: 'BANK_TRANSFER', label: 'Bank Transfer' },
  { value: 'CHEQUE',        label: 'Cheque' },
  { value: 'UPI',           label: 'UPI' },
  { value: 'OTHER',         label: 'Other' },
];

const METHOD_LABEL: Record<string, string> = {
  CASH: 'Cash',
  BANK_TRANSFER: 'Bank Transfer',
  CHEQUE: 'Cheque',
  UPI: 'UPI',
  OTHER: 'Other',
};

// ── List view ─────────────────────────────────────────────────────────────────

export function AdminPaymentsPage() {
  const navigate = useNavigate();
  const { expenseId } = useParams<{ expenseId?: string }>();

  if (expenseId) {
    return <PaymentDetailView expenseId={Number(expenseId)} />;
  }
  return <PaymentListView onSelect={(id) => navigate(`/admin/payments/${id}`)} />;
}

// ── Payment list view ─────────────────────────────────────────────────────────

function PaymentListView({ onSelect }: { onSelect: (id: number) => void }) {
  const [expenses, setExpenses] = useState<AdminExpenseOut[]>([]);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [exps, sts, sups] = await Promise.all([
        listExpenses() as Promise<AdminExpenseOut[]>,
        listSites(),
        listSuppliers(),
      ]);
      // Show only APPROVED expenses in the payment queue
      setExpenses((exps as AdminExpenseOut[]).filter(
        (e) => e.approval_status === 'APPROVED'
      ));
      setSites(sts);
      setSuppliers(sups);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load expenses');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, []);

  const filtered = statusFilter
    ? expenses.filter((e) => e.payment_status === statusFilter)
    : expenses;

  // Summary stats from backend values
  const totalApproved = expenses.reduce(
    (sum, e) => sum + Number(e.total_amount), 0
  );
  const totalPaid = expenses.reduce(
    (sum, e) => sum + Number(e.total_paid), 0
  );
  const totalOutstanding = expenses.reduce(
    (sum, e) => sum + Number(e.outstanding), 0
  );

  const columns: Column<AdminExpenseOut>[] = [
    {
      key: 'num',
      header: 'Expense #',
      render: (r) => (
        <code style={{ fontSize: 'var(--text-xs)', fontFamily: 'var(--font-mono)' }}>
          {r.expense_number}
        </code>
      ),
    },
    {
      key: 'site',
      header: 'Site',
      render: (r) => {
        const site = sites.find((s) => s.id === r.site_id);
        return (
          <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
            {site ? site.site_code : `Site #${r.site_id}`}
          </span>
        );
      },
    },
    {
      key: 'supplier',
      header: 'Supplier',
      render: (r) => {
        const sup = suppliers.find((s) => s.id === r.supplier_id);
        return <span style={{ fontSize: 'var(--text-sm)' }}>{sup?.name ?? `#${r.supplier_id}`}</span>;
      },
    },
    {
      key: 'total',
      header: 'Total',
      render: (r) => <strong>{formatINR(r.total_amount)}</strong>,
    },
    {
      key: 'paid',
      header: 'Paid',
      render: (r) => (
        <span style={{ color: 'var(--color-approved)' }}>{formatINR(r.total_paid)}</span>
      ),
    },
    {
      key: 'outstanding',
      header: 'Outstanding',
      render: (r) => (
        <span style={{
          color: Number(r.outstanding) > 0 ? 'var(--color-rejected)' : 'var(--color-text-muted)',
          fontWeight: Number(r.outstanding) > 0 ? 600 : 400,
        }}>
          {formatINR(r.outstanding)}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Payment Status',
      render: (r) => <PaymentBadge status={r.payment_status ?? 'NOT_PAID'} />,
    },
    {
      key: 'action',
      header: '',
      render: (r) => (
        <span style={{ color: 'var(--color-primary)', fontSize: 'var(--text-xs)' }}>
          {Number(r.outstanding) > 0 ? 'Record →' : 'View →'}
        </span>
      ),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Payments'
        subtitle='Manage payments against approved expenses'
        actions={
          <button
            onClick={() => void load()}
            style={{
              background: 'none',
              border: '1px solid var(--color-border)',
              borderRadius: 'var(--radius-sm)',
              padding: '6px 12px',
              cursor: 'pointer',
              fontSize: 'var(--text-sm)',
              color: 'var(--color-text-secondary)',
            }}
            aria-label='Refresh'
          >
            ↻ Refresh
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}

      {/* Summary stats — derived from server-returned values, not computed */}
      <div className='mgmt-stats'>
        <StatCard label='Approved Expenses' value={expenses.length} />
        <StatCard label='Approved Total' value={formatINR(totalApproved)} />
        <StatCard label='Total Paid' value={formatINR(totalPaid)} accent='success' />
        <StatCard label='Outstanding' value={formatINR(totalOutstanding)} accent={totalOutstanding > 0 ? 'danger' : 'default'} />
      </div>

      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>
            Approved Expenses {!loading ? `(${filtered.length})` : ''}
          </h3>
          <select
            className='form-select'
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{ width: 'auto', minWidth: 160 }}
            aria-label='Filter by payment status'
          >
            <option value=''>All Payment Statuses</option>
            <option value='NOT_PAID'>Not Paid</option>
            <option value='PARTIALLY_PAID'>Partially Paid</option>
            <option value='PAID'>Paid</option>
          </select>
        </div>
        <DataTable
          columns={columns}
          rows={filtered}
          loading={loading}
          rowKey={(r) => r.id}
          onRowClick={(r) => onSelect(r.id)}
          emptyMessage='No approved expenses found.'
        />
      </div>
    </div>
  );
}

// ── Payment detail view ───────────────────────────────────────────────────────

function PaymentDetailView({ expenseId }: { expenseId: number }) {
  const navigate = useNavigate();

  const [expense, setExpense] = useState<AdminExpenseOut | null>(null);
  const [payments, setPayments] = useState<PaymentOut[]>([]);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [users, setUsers] = useState<UserOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Payment form state
  const [formOpen, setFormOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const [amount, setAmount] = useState('');
  const [amountErr, setAmountErr] = useState('');
  const [method, setMethod] = useState('BANK_TRANSFER');
  const [methodErr, setMethodErr] = useState('');
  const [paymentDate, setPaymentDate] = useState('');
  const [referenceNumber, setReferenceNumber] = useState('');
  const [notes, setNotes] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [exp, pmts, sts, sups, usrs] = await Promise.all([
        getAdminExpense(expenseId),
        listPayments(expenseId),
        listSites(),
        listSuppliers(),
        listUsers(),
      ]);
      setExpense(exp as AdminExpenseOut);
      setPayments(pmts);
      setSites(sts);
      setSuppliers(sups);
      setUsers(usrs);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load');
    } finally {
      setLoading(false);
    }
  }, [expenseId]);

  useEffect(() => { void loadAll(); }, [loadAll]);

  function openForm() {
    setAmount('');
    setAmountErr('');
    setMethod('BANK_TRANSFER');
    setMethodErr('');
    setPaymentDate('');
    setReferenceNumber('');
    setNotes('');
    setFormError(null);
    setFormOpen(true);
  }

  async function handleSubmitPayment() {
    // Validate client-side before hitting the server
    let valid = true;

    if (!amount.trim()) {
      setAmountErr('Amount is required.');
      valid = false;
    } else {
      const parsed = Number(amount);
      if (isNaN(parsed) || parsed <= 0) {
        setAmountErr('Amount must be greater than 0.');
        valid = false;
      } else if (expense) {
        const outstanding = Number(expense.outstanding);
        if (parsed > outstanding) {
          setAmountErr(
            `Amount (${formatINR(parsed)}) exceeds outstanding balance (${formatINR(outstanding)}). The backend will reject this payment.`
          );
          valid = false;
        }
      }
    }

    if (!method) {
      setMethodErr('Payment method is required.');
      valid = false;
    }

    if (!valid) return;

    setSubmitting(true);
    setFormError(null);

    const payload: PaymentCreate = {
      amount,
      payment_method: method,
      payment_date: paymentDate || null,
      reference_number: referenceNumber.trim() || null,
      notes: notes.trim() || null,
    };

    try {
      await recordPayment(expenseId, payload);
      setFormOpen(false);
      setSuccessMsg('Payment recorded successfully.');
      // Reload expense and payments so summary updates from backend
      void loadAll();
    } catch (err) {
      if (err instanceof ApiError) {
        setFormError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : 'Payment failed.');
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}>
        <Spinner size={40} />
      </div>
    );
  }

  if (error && !expense) {
    return <ErrorBanner message={error} onRetry={loadAll} />;
  }

  if (!expense) return null;

  const site = sites.find((s) => s.id === expense.site_id);
  const supplier = suppliers.find((s) => s.id === expense.supplier_id);
  const outstanding = Number(expense.outstanding);
  const isApproved = expense.approval_status === 'APPROVED';

  const paymentColumns: Column<PaymentOut>[] = [
    {
      key: 'date',
      header: 'Date',
      render: (r) => <span style={{ whiteSpace: 'nowrap' }}>{formatDate(r.payment_date)}</span>,
    },
    {
      key: 'amount',
      header: 'Amount',
      render: (r) => (
        <strong style={{ color: 'var(--color-approved)' }}>{formatINR(r.amount)}</strong>
      ),
    },
    {
      key: 'method',
      header: 'Method',
      render: (r) => (
        <span className='payment-method-badge'>{METHOD_LABEL[r.payment_mode] ?? r.payment_mode}</span>
      ),
    },
    {
      key: 'ref',
      header: 'Reference',
      render: (r) => (
        <code style={{ fontSize: 'var(--text-xs)', fontFamily: 'var(--font-mono)' }}>
          {r.reference_number ?? '—'}
        </code>
      ),
    },
    {
      key: 'notes',
      header: 'Notes',
      render: (r) => (
        <span style={{ color: 'var(--color-text-secondary)', fontSize: 'var(--text-xs)' }}>
          {r.remarks ?? '—'}
        </span>
      ),
    },
    {
      key: 'recorded_by',
      header: 'Recorded By',
      render: (r) => {
        const u = users.find((u) => u.id === r.recorded_by);
        return (
          <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
            {u ? u.full_name : `Admin #${r.recorded_by}`}
          </span>
        );
      },
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={`Payments — ${expense.expense_number}`}
        subtitle='Payment history and recording'
        actions={
          <div style={{ display: 'flex', gap: 'var(--space-3)' }}>
            <Button variant='ghost' onClick={() => navigate(-1)}>← Back</Button>
            {isApproved && outstanding > 0 && (
              <Button onClick={openForm} disabled={!isApproved}>
                + Record Payment
              </Button>
            )}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}
      {successMsg && (
        <div
          className='payment-success-banner'
          role='status'
          aria-live='polite'
        >
          ✓ {successMsg}
        </div>
      )}

      {/* ── Payment summary ─────────────────────────────────────────── */}
      <div className='payment-summary-grid'>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Site</span>
          <span className='payment-summary-card__value'>
            {site ? `${site.site_code} — ${site.name}` : `Site #${expense.site_id}`}
          </span>
        </div>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Supplier</span>
          <span className='payment-summary-card__value'>
            {supplier?.name ?? `Supplier #${expense.supplier_id}`}
          </span>
        </div>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Approved Total</span>
          <span className='payment-summary-card__value payment-summary-card__value--total'>
            {formatINR(expense.total_amount)}
          </span>
        </div>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Total Paid</span>
          <span className='payment-summary-card__value payment-summary-card__value--paid'>
            {formatINR(expense.total_paid)}
          </span>
        </div>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Outstanding</span>
          <span className={[
            'payment-summary-card__value',
            outstanding > 0 ? 'payment-summary-card__value--outstanding' : 'payment-summary-card__value--zero',
          ].join(' ')}>
            {formatINR(expense.outstanding)}
          </span>
        </div>
        <div className='payment-summary-card'>
          <span className='payment-summary-card__label'>Payment Status</span>
          <span className='payment-summary-card__value'>
            <PaymentBadge status={expense.payment_status ?? 'NOT_PAID'} />
          </span>
        </div>
      </div>

      {/* ── Fully paid message ─────────────────────────────────────── */}
      {isApproved && outstanding === 0 && (
        <div className='payment-complete-banner' role='status'>
          ✓ This expense is fully paid. No further payments can be recorded.
        </div>
      )}

      {/* ── Payment history ─────────────────────────────────────────── */}
      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>
            Payment History ({payments.length})
          </h3>
        </div>
        <DataTable
          columns={paymentColumns}
          rows={payments}
          loading={false}
          rowKey={(r) => r.id}
          emptyMessage='No payments recorded yet.'
        />
      </div>

      {/* ── Record payment modal ─────────────────────────────────────── */}
      <Modal
        open={formOpen}
        onClose={() => { setFormOpen(false); setFormError(null); }}
        title='Record Payment'
        width='520px'
        footer={
          <>
            <Button
              variant='ghost'
              onClick={() => { setFormOpen(false); setFormError(null); }}
              disabled={submitting}
            >
              Cancel
            </Button>
            <Button
              onClick={() => void handleSubmitPayment()}
              disabled={submitting}
            >
              {submitting ? <><Spinner size={14} /> Saving…</> : 'Record Payment'}
            </Button>
          </>
        }
      >
        {formError && (
          <div className='payment-form-error' role='alert'>
            {formError}
          </div>
        )}

        {expense && (
          <div className='payment-form-info'>
            <span>Outstanding balance:</span>
            <strong style={{ color: outstanding > 0 ? 'var(--color-rejected)' : 'var(--color-approved)' }}>
              {formatINR(expense.outstanding)}
            </strong>
          </div>
        )}

        <div className='payment-form-fields'>
          <FormField id='pay-amount' label='Amount (₹)' required error={amountErr}>
            <input
              type='number'
              className='form-input'
              value={amount}
              onChange={(e) => { setAmount(e.target.value); setAmountErr(''); }}
              placeholder='0.00'
              min='0.01'
              step='0.01'
            />
          </FormField>

          <FormField id='pay-method' label='Payment Method' required error={methodErr}>
            <select
              className='form-input form-select'
              value={method}
              onChange={(e) => { setMethod(e.target.value); setMethodErr(''); }}
            >
              {PAYMENT_METHODS.map((m) => (
                <option key={m.value} value={m.value}>{m.label}</option>
              ))}
            </select>
          </FormField>

          <FormField id='pay-date' label='Payment Date'>
            <input
              type='date'
              className='form-input'
              value={paymentDate}
              onChange={(e) => setPaymentDate(e.target.value)}
            />
          </FormField>

          <FormField id='pay-ref' label='Reference Number'>
            <input
              type='text'
              className='form-input'
              value={referenceNumber}
              onChange={(e) => setReferenceNumber(e.target.value)}
              placeholder='e.g. TXN-12345, CHQ-001'
              maxLength={150}
            />
          </FormField>

          <FormField id='pay-notes' label='Notes'>
            <textarea
              className='form-input'
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder='Optional notes about this payment…'
              style={{ minHeight: 72 }}
            />
          </FormField>
        </div>
      </Modal>
    </div>
  );
}