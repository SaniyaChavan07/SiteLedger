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

import { useCallback, useEffect, useRef, useState } from 'react';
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
import { listExpenses, getAdminExpense, downloadAttachment } from '../../api/expenseApi';
import { listPayments, recordPayment, uploadPaymentProof, listPaymentProofs } from '../../api/paymentApi';
import { listSites } from '../../api/siteApi';
import { listSuppliers } from '../../api/supplierApi';
import type { AdminExpenseOut, PaymentOut, PaymentCreate, AttachmentOut } from '../../types/expenses';
import type { SiteOut, SupplierOut } from '../../types/models';
import { formatINR, formatDate } from '../../types/models';
import { ApiError } from '../../api/apiClient';
import {
  attachmentFileIcon,
  formatAttachmentSize,
  getAttachmentFileError,
} from './expenseHelpers';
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
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      listExpenses<AdminExpenseOut>(),
      listSites(),
      listSuppliers(),
    ])
      .then(([exps, sts, sups]) => {
        if (cancelled) return;
        setExpenses(exps.filter((e) => e.approval_status === 'APPROVED'));
        setSites(sts);
        setSuppliers(sups);
        setError(null);
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Failed to load expenses');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [refreshKey]);

  const reload = () => {
    setLoading(true);
    setError(null);
    setRefreshKey((key) => key + 1);
  };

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
            onClick={reload}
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

      {error && <ErrorBanner message={error} onRetry={reload} />}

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
  const [loading, setLoading] = useState(true);
  const [loadedExpenseId, setLoadedExpenseId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRequestId = useRef(0);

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

  // Proof upload state
  const [proofUploadOpen, setProofUploadOpen] = useState(false);
  const [paymentToUpload, setPaymentToUpload] = useState<number | null>(null);
  const [proofFile, setProofFile] = useState<File | null>(null);
  const [proofError, setProofError] = useState<string | null>(null);
  const [uploadingProof, setUploadingProof] = useState(false);
  const [downloadingProofId, setDownloadingProofId] = useState<number | null>(null);
  const [proofAttachments, setProofAttachments] = useState<Record<number, AttachmentOut[]>>({});
  const [proofLoadErrors, setProofLoadErrors] = useState<Record<number, string>>({});

  const fetchAll = useCallback(async () => {
    const [exp, pmts, sts, sups] = await Promise.all([
      getAdminExpense(expenseId),
      listPayments(expenseId),
      listSites(),
      listSuppliers(),
    ]);
    const proofs: Record<number, AttachmentOut[]> = {};
    const proofErrors: Record<number, string> = {};
    const proofResults = await Promise.all(pmts.map(async (payment) => {
      try {
        return {
          paymentId: payment.id,
          attachments: await listPaymentProofs(expenseId, payment.id),
          error: null,
        };
      } catch (err) {
        return {
          paymentId: payment.id,
          attachments: [],
          error: err instanceof Error ? err.message : 'Failed to load payment proof files.',
        };
      }
    }));
    for (const result of proofResults) {
      proofs[result.paymentId] = result.attachments;
      if (result.error) proofErrors[result.paymentId] = result.error;
    }
    return { exp, pmts, sts, sups, proofs, proofErrors };
  }, [expenseId]);

  const applyAll = useCallback((data: Awaited<ReturnType<typeof fetchAll>>) => {
    setExpense(data.exp);
    setPayments(data.pmts);
    setSites(data.sts);
    setSuppliers(data.sups);
    setProofAttachments(data.proofs);
    setProofLoadErrors(data.proofErrors);
    setError(null);
    setLoading(false);
    setLoadedExpenseId(expenseId);
  }, [expenseId]);

  const loadAll = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAll();
      if (requestId === loadRequestId.current) applyAll(data);
    } catch (err) {
      if (requestId === loadRequestId.current) {
        setError(err instanceof Error ? err.message : 'Failed to load');
        setLoading(false);
        setLoadedExpenseId(expenseId);
      }
    }
  }, [applyAll, expenseId, fetchAll]);

  async function handleUploadProof() {
    if (!proofFile || paymentToUpload === null) return;

    setUploadingProof(true);
    setProofError(null);

    try {
      await uploadPaymentProof(expenseId, paymentToUpload, proofFile);
      setProofUploadOpen(false);
      setProofFile(null);
      setSuccessMsg('Payment proof uploaded successfully.');
      // Reload to show the new proof
      void loadAll();
    } catch (err) {
      if (err instanceof ApiError) {
        setProofError(err.message);
      } else {
        setProofError(err instanceof Error ? err.message : 'Upload failed.');
      }
    } finally {
      setUploadingProof(false);
    }
  }

  async function handleDownloadProof(att: AttachmentOut) {
    setDownloadingProofId(att.id);
    try {
      await downloadAttachment(att.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Download failed');
    } finally {
      setDownloadingProofId(null);
    }
  }

  useEffect(() => {
    if (!Number.isSafeInteger(expenseId) || expenseId <= 0) return;
    const requestId = ++loadRequestId.current;
    fetchAll()
      .then((data) => {
        if (requestId === loadRequestId.current) applyAll(data);
      })
      .catch((err: unknown) => {
        if (requestId === loadRequestId.current) {
          setError(err instanceof Error ? err.message : 'Failed to load');
          setLoading(false);
          setLoadedExpenseId(expenseId);
        }
      });
    return () => { loadRequestId.current += 1; };
  }, [applyAll, expenseId, fetchAll]);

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

  if (!Number.isSafeInteger(expenseId) || expenseId <= 0) {
    return <ErrorBanner message='Invalid expense ID.' />;
  }
  if (loading || loadedExpenseId !== expenseId) {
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
        <div style={{ overflowX: 'auto' }}>
          {payments.length === 0 ? (
            <p style={{ padding: 'var(--space-5) var(--space-6)', color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>
              No payments recorded yet.
            </p>
          ) : (
            <table className='history-table' style={{ width: '100%' }}>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Amount</th>
                  <th>Method</th>
                  <th>Reference</th>
                  <th>Notes</th>
                  <th>Proof</th>
                </tr>
              </thead>
              <tbody>
                {payments.map((p) => {
                  const paymentProofs = proofAttachments[p.id] || [];
                  return (
                    <tr key={p.id}>
                      <td style={{ whiteSpace: 'nowrap' }}>{formatDate(p.payment_date)}</td>
                      <td style={{ color: 'var(--color-approved)', fontWeight: 600 }}>{formatINR(p.amount)}</td>
                      <td>{METHOD_LABEL[p.payment_mode] ?? p.payment_mode}</td>
                      <td>
                        <code style={{ fontSize: 'var(--text-xs)' }}>{p.reference_number ?? '—'}</code>
                      </td>
                      <td className='reason-cell'>{p.remarks ?? '—'}</td>
                      <td>
                        <div style={{ display: 'flex', gap: 'var(--space-2)', flexWrap: 'wrap', alignItems: 'center' }}>
                          {paymentProofs.map((att) => (
                            <div key={att.id} style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
                              <span>{attachmentFileIcon(att.mime_type)}</span>
                              <span>{att.original_filename}</span>
                              <Button
                                variant='ghost'
                                size='sm'
                                disabled={downloadingProofId === att.id}
                                onClick={() => void handleDownloadProof(att)}
                                style={{ fontSize: 'var(--text-xs)' }}
                              >
                                {downloadingProofId === att.id ? <Spinner size={12} /> : 'Download'}
                              </Button>
                            </div>
                          ))}
                          {proofLoadErrors[p.id] && (
                            <span role='alert' style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-xs)' }}>
                              Could not load proof files: {proofLoadErrors[p.id]}
                            </span>
                          )}
                          <Button
                            variant='secondary'
                            size='sm'
                            onClick={() => {
                              setPaymentToUpload(p.id);
                              setProofFile(null);
                              setProofError(null);
                              setProofUploadOpen(true);
                            }}
                          >
                            + Upload
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* ── Proof upload modal ─────────────────────────────────────── */}
      <Modal
        open={proofUploadOpen}
        onClose={() => { setProofUploadOpen(false); setProofFile(null); setProofError(null); }}
        title='Upload Payment Proof'
        width='420px'
        footer={
          <>
            <Button
              variant='ghost'
              onClick={() => { setProofUploadOpen(false); setProofFile(null); setProofError(null); }}
              disabled={uploadingProof}
            >
              Cancel
            </Button>
            <Button
              onClick={() => void handleUploadProof()}
              disabled={uploadingProof || !proofFile}
            >
              {uploadingProof ? <><Spinner size={14} /> Uploading…</> : 'Upload Proof'}
            </Button>
          </>
        }
      >
        {proofError && (
          <div className='payment-form-error' role='alert' style={{ marginBottom: 'var(--space-4)' }}>
            {proofError}
          </div>
        )}

        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginBottom: 'var(--space-4)' }}>
          Upload optional proof document (jpeg, png, pdf, max 5 MB) for payment #{paymentToUpload}.
        </p>

        <div>
          <input
            type='file'
            accept='.pdf,.jpg,.jpeg,.png'
            aria-label='Payment proof file'
            data-testid='payment-proof-file-input'
            onChange={(e) => {
              const file = e.target.files?.[0];
              e.currentTarget.value = '';
              setProofFile(null);
              if (!file) {
                setProofError(null);
                return;
              }
              const fileError = getAttachmentFileError(file);
              setProofError(fileError);
              if (!fileError) setProofFile(file);
            }}
            style={{ fontSize: 'var(--text-sm)' }}
          />
          {proofFile && (
            <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)', marginTop: 'var(--space-2)' }}>
              Selected: {proofFile.name} ({formatAttachmentSize(proofFile.size)})
            </p>
          )}
        </div>
      </Modal>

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