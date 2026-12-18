/**
 * AdminExpenseReviewPage — Full expense review for Admin.
 *
 * Shows expense detail, payment summary (for APPROVED), invoice downloads,
 * approval history, and Approve/Return/Reject decision controls.
 *
 * The Approve dialog optionally accepts an initial payment amount and method,
 * which the backend records atomically in the same transaction as the approval.
 *
 * Rules:
 *  - Never compute financial totals — always use backend values.
 *  - Payment summary only shown for APPROVED expenses.
 *  - approveExpense() sends ApproveRequest with optional initial_payment.
 *  - Duplicates are not possible: a new approval cannot be triggered twice.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  ErrorBanner,
  FormField,
  Modal,
  PageHeader,
  PaymentBadge,
  Spinner,
} from '../../components';
import {
  getAdminExpense,
  approveExpense,
  returnExpense,
  rejectExpense,
  getApprovalHistory,
  downloadAttachment,
} from '../../api/expenseApi';
import { listPayments } from '../../api/paymentApi';
import { listSuppliers } from '../../api/supplierApi';
import { listCategories } from '../../api/categoryApi';
import { listSites } from '../../api/siteApi';
import { listUsers } from '../../api/userApi';
import type {
  AdminExpenseOut,
  ApprovalEventOut,
  AttachmentOut,
  PaymentOut,
  InitialPaymentIn,
} from '../../types/expenses';
import type { SupplierOut, CategoryOut, SiteOut, UserOut } from '../../types/models';
import { formatINR, formatDate } from '../../types/models';
import { attachmentFileIcon, formatAttachmentSize } from './expenseHelpers';
import './ExpenseDetailPage.css';
import '../ManagementPage.css';

const DECISION_LABEL: Record<string, string> = {
  APPROVED: 'Approved',
  RETURNED: 'Returned',
  REJECTED: 'Rejected',
  SUBMITTED: 'Submitted',
};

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

export function AdminExpenseReviewPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const expenseId = Number(id);

  const [expense, setExpense] = useState<AdminExpenseOut | null>(null);
  const [history, setHistory] = useState<ApprovalEventOut[]>([]);
  const [payments, setPayments] = useState<PaymentOut[]>([]);
  const [paymentsError, setPaymentsError] = useState<string | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [users, setUsers] = useState<UserOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadedExpenseId, setLoadedExpenseId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRequestId = useRef(0);

  // Approve dialog state
  const [approveOpen, setApproveOpen] = useState(false);
  const [approving, setApproving] = useState(false);
  // Optional initial payment during approval
  const [includeInitialPayment, setIncludeInitialPayment] = useState(false);
  const [initAmount, setInitAmount] = useState('');
  const [initAmountErr, setInitAmountErr] = useState('');
  const [initMethod, setInitMethod] = useState('BANK_TRANSFER');
  const [initRef, setInitRef] = useState('');
  const [initNotes, setInitNotes] = useState('');

  // Return/Reject modal state
  const [returnOpen, setReturnOpen] = useState(false);
  const [returnReason, setReturnReason] = useState('');
  const [returnReasonErr, setReturnReasonErr] = useState('');
  const [returning, setReturning] = useState(false);

  const [rejectOpen, setRejectOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [rejectReasonErr, setRejectReasonErr] = useState('');
  const [rejecting, setRejecting] = useState(false);

  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Download
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const fetchReviewData = useCallback(async () => {
    const [exp, hist, sups, cats, sts, usrs] = await Promise.all([
      getAdminExpense(expenseId),
      getApprovalHistory(expenseId),
      listSuppliers(),
      listCategories(),
      listSites(),
      listUsers(),
    ]);

    let pmts: PaymentOut[] = [];
    let paymentLoadError: string | null = null;
    if (exp.approval_status === 'APPROVED') {
      try {
        pmts = await listPayments(expenseId);
      } catch (err) {
        paymentLoadError =
          err instanceof Error ? err.message : 'Failed to load payment history.';
      }
    }

    return { exp, hist, sups, cats, sts, usrs, pmts, paymentLoadError };
  }, [expenseId]);

  const applyReviewData = useCallback((data: Awaited<ReturnType<typeof fetchReviewData>>) => {
    setExpense(data.exp);
    setHistory(data.hist);
    setSuppliers(data.sups);
    setCategories(data.cats);
    setSites(data.sts);
    setUsers(data.usrs);
    setPayments(data.pmts);
    setPaymentsError(data.paymentLoadError);
    setError(null);
    setLoading(false);
    setLoadedExpenseId(expenseId);
  }, [expenseId]);

  const loadAll = useCallback(async () => {
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReviewData();
      if (requestId === loadRequestId.current) applyReviewData(data);
    } catch (err) {
      if (requestId === loadRequestId.current) {
        setError(err instanceof Error ? err.message : 'Failed to load expense');
        setLoading(false);
        setLoadedExpenseId(expenseId);
      }
    }
  }, [applyReviewData, expenseId, fetchReviewData]);

  useEffect(() => {
    if (!Number.isSafeInteger(expenseId) || expenseId <= 0) return;
    const requestId = ++loadRequestId.current;
    fetchReviewData()
      .then((data) => {
        if (requestId === loadRequestId.current) applyReviewData(data);
      })
      .catch((err: unknown) => {
        if (requestId === loadRequestId.current) {
          setError(err instanceof Error ? err.message : 'Failed to load expense');
          setLoading(false);
          setLoadedExpenseId(expenseId);
        }
      });
    return () => { loadRequestId.current += 1; };
  }, [applyReviewData, expenseId, fetchReviewData]);

  async function handleApprove() {
    // Validate initial payment fields if the checkbox is checked
    if (includeInitialPayment) {
      if (!initAmount.trim() || Number(initAmount) <= 0) {
        setInitAmountErr('Initial payment amount must be greater than 0.');
        return;
      }
      if (expense && Number(initAmount) > Number(expense.total_amount)) {
        setInitAmountErr(
          'Initial payment cannot exceed the expense total (' + formatINR(expense.total_amount) + ').'
        );
        return;
      }
    }

    setApproving(true);
    try {
      let initialPayment: InitialPaymentIn | null = null;
      if (includeInitialPayment && initAmount.trim()) {
        initialPayment = {
          amount: initAmount,
          payment_method: initMethod,
          reference_number: initRef.trim() || null,
          notes: initNotes.trim() || null,
        };
      }
      await approveExpense(expenseId, initialPayment);
      setApproveOpen(false);
      setIncludeInitialPayment(false);
      setInitAmount('');
      setInitRef('');
      setInitNotes('');
      setSuccessMsg(
        includeInitialPayment
          ? 'Expense approved and initial payment recorded.'
          : 'Expense approved successfully.'
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval failed');
      setApproveOpen(false);
    } finally {
      setApproving(false);
    }
  }

  async function handleReturn() {
    if (!returnReason.trim()) {
      setReturnReasonErr('A reason is required to return an expense.');
      return;
    }
    setReturning(true);
    setReturnReasonErr('');
    try {
      await returnExpense(expenseId, returnReason.trim());
      setReturnOpen(false);
      setReturnReason('');
      setSuccessMsg('Expense returned to operator for correction.');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Return failed');
      setReturnOpen(false);
    } finally {
      setReturning(false);
    }
  }

  async function handleReject() {
    if (!rejectReason.trim()) {
      setRejectReasonErr('A reason is required to reject an expense.');
      return;
    }
    setRejecting(true);
    setRejectReasonErr('');
    try {
      await rejectExpense(expenseId, rejectReason.trim());
      setRejectOpen(false);
      setRejectReason('');
      setSuccessMsg('Expense rejected.');
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Rejection failed');
      setRejectOpen(false);
    } finally {
      setRejecting(false);
    }
  }

  async function handleDownload(att: AttachmentOut) {
    setDownloadingId(att.id);
    setDownloadError(null);
    try {
      await downloadAttachment(att.id);
    } catch (err) {
      setDownloadError(err instanceof Error ? err.message : 'Download failed');
    } finally {
      setDownloadingId(null);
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
  const category = categories.find((c) => c.id === expense.category_id);
  const creator = users.find((u) => u.id === expense.created_by);

  const isSubmitted = expense.approval_status === 'SUBMITTED';
  const isApproved = expense.approval_status === 'APPROVED';

  const decisionColor: Record<string, string> = {
    APPROVED: 'var(--color-approved)',
    RETURNED: 'var(--color-returned)',
    REJECTED: 'var(--color-rejected)',
    SUBMITTED: 'var(--color-submitted)',
  };

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={expense.expense_number}
        subtitle='Admin expense review'
        actions={
          <div style={{ display: 'flex', gap: 'var(--space-3)', flexWrap: 'wrap' }}>
            <Button variant='ghost' onClick={() => navigate(-1)}>Back</Button>
            {isApproved && (
              <Button
                variant='secondary'
                onClick={() => navigate('/admin/payments/' + expenseId)}
              >
                Manage Payments
              </Button>
            )}
            {isSubmitted && (
              <>
                <Button variant='secondary' onClick={() => { setReturnReason(''); setReturnReasonErr(''); setReturnOpen(true); }}>
                  Return
                </Button>
                <Button variant='danger' onClick={() => { setRejectReason(''); setRejectReasonErr(''); setRejectOpen(true); }}>
                  Reject
                </Button>
                <Button onClick={() => {
                  setIncludeInitialPayment(false);
                  setInitAmount('');
                  setInitAmountErr('');
                  setInitMethod('BANK_TRANSFER');
                  setInitRef('');
                  setInitNotes('');
                  setApproveOpen(true);
                }}>
                  Approve
                </Button>
              </>
            )}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}
      {successMsg && (
        <div
          style={{
            padding: 'var(--space-4)',
            background: 'var(--color-approved-bg)',
            border: '1px solid var(--color-approved)',
            borderRadius: 'var(--radius-md)',
            color: 'var(--color-approved)',
            fontSize: 'var(--text-sm)',
          }}
          role='status'
          aria-live='polite'
        >
          {successMsg}
        </div>
      )}

      <div className='expense-detail'>
        {/* Overview */}
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>Overview</span>
            <span style={{
              display: 'inline-block', padding: '2px 10px',
              borderRadius: 'var(--radius-full)', fontSize: 'var(--text-xs)',
              fontWeight: 'var(--fw-semibold)', textTransform: 'uppercase',
              background: 'var(--color-draft-bg)', color: 'var(--color-draft)',
            }}>
              {expense.approval_status}
            </span>
          </div>
          <div className='detail-section__body'>
            <div className='expense-detail__meta-grid'>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site</span>
                <span className='expense-detail__meta-value'>
                  {site ? site.site_code + ' — ' + site.name : 'Site #' + expense.site_id}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Supplier</span>
                <span className='expense-detail__meta-value'>
                  {supplier?.name ?? 'Supplier #' + expense.supplier_id}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Category</span>
                <span className='expense-detail__meta-value'>
                  {category?.name ?? 'Category #' + expense.category_id}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Created By</span>
                <span className='expense-detail__meta-value'>
                  {creator ? creator.full_name + ' (' + creator.email + ')' : 'User #' + expense.created_by}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Invoice Date</span>
                <span className='expense-detail__meta-value'>
                  {expense.invoice_date ? formatDate(expense.invoice_date) : '—'}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Supplier Invoice #</span>
                <span className='expense-detail__meta-value'>
                  {expense.supplier_invoice_number ?? '—'}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Submitted</span>
                <span className='expense-detail__meta-value'>
                  {expense.submitted_at ? formatDate(expense.submitted_at) : '—'}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Created</span>
                <span className='expense-detail__meta-value'>
                  {formatDate(expense.created_at)}
                </span>
              </div>
            </div>
            {expense.notes && (
              <p style={{ marginTop: 'var(--space-4)', fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
                {expense.notes}
              </p>
            )}
          </div>
        </div>

        {/* Line Items */}
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>Line Items</span>
          </div>
          <div style={{ overflowX: 'auto' }}>
            {expense.items.length === 0 ? (
              <p style={{ padding: 'var(--space-5) var(--space-6)', color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>
                No line items.
              </p>
            ) : (
              <table className='line-items-table' style={{ width: '100%' }}>
                <thead>
                  <tr>
                    <th>Item</th>
                    <th>Unit</th>
                    <th style={{ textAlign: 'right' }}>Qty</th>
                    <th style={{ textAlign: 'right' }}>Unit Price</th>
                    <th style={{ textAlign: 'right' }}>Line Total</th>
                  </tr>
                </thead>
                <tbody>
                  {expense.items.map((item) => (
                    <tr key={item.id}>
                      <td style={{ fontSize: 'var(--text-sm)' }}>{item.item_name}</td>
                      <td style={{ fontSize: 'var(--text-sm)' }}>{item.unit}</td>
                      <td style={{ textAlign: 'right', fontSize: 'var(--text-sm)' }}>{item.quantity}</td>
                      <td style={{ textAlign: 'right', fontSize: 'var(--text-sm)' }}>{formatINR(item.unit_price)}</td>
                      <td style={{ textAlign: 'right', fontWeight: 600, fontSize: 'var(--text-sm)' }}>{formatINR(item.line_total)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <div className='detail-totals'>
            <div className='detail-total-row'>
              <span className='detail-total-row__label'>Subtotal</span>
              <span className='detail-total-row__value'>{formatINR(expense.subtotal)}</span>
            </div>
            {Number(expense.additional_charges) > 0 && (
              <div className='detail-total-row'>
                <span className='detail-total-row__label'>Additional Charges</span>
                <span className='detail-total-row__value'>{formatINR(expense.additional_charges)}</span>
              </div>
            )}
            <div className='detail-total-row detail-total-row--grand'>
              <span className='detail-total-row__label'>Total Amount</span>
              <span className='detail-total-row__value'>{formatINR(expense.total_amount)}</span>
            </div>
          </div>
        </div>

        {/* Payment Summary — only for APPROVED expenses */}
        {isApproved && (
          <div className='detail-section'>
            <div className='detail-section__header'>
              <span className='detail-section__title'>Payment Summary</span>
              <PaymentBadge status={expense.payment_status ?? 'NOT_PAID'} />
            </div>
            <div className='detail-section__body'>
              <div className='expense-detail__meta-grid'>
                <div className='expense-detail__meta-item'>
                  <span className='expense-detail__meta-label'>Total Approved</span>
                  <span className='expense-detail__meta-value' style={{ color: 'var(--color-primary)', fontWeight: 700 }}>
                    {formatINR(expense.total_amount)}
                  </span>
                </div>
                <div className='expense-detail__meta-item'>
                  <span className='expense-detail__meta-label'>Total Paid</span>
                  <span className='expense-detail__meta-value' style={{ color: 'var(--color-approved)' }}>
                    {formatINR(expense.total_paid)}
                  </span>
                </div>
                <div className='expense-detail__meta-item'>
                  <span className='expense-detail__meta-label'>Outstanding</span>
                  <span className='expense-detail__meta-value' style={{
                    color: Number(expense.outstanding) > 0 ? 'var(--color-rejected)' : 'var(--color-text-muted)',
                    fontWeight: Number(expense.outstanding) > 0 ? 700 : 400,
                  }}>
                    {formatINR(expense.outstanding)}
                  </span>
                </div>
              </div>
              {Number(expense.outstanding) > 0 && (
                <div style={{ marginTop: 'var(--space-4)' }}>
                  <Button
                    size='sm'
                    onClick={() => navigate('/admin/payments/' + expenseId)}
                  >
                    Record Payment
                  </Button>
                </div>
              )}

              {/* Recent payments summary */}
              {paymentsError && <ErrorBanner message={paymentsError} />}
              {payments.length > 0 && (
                <div style={{ marginTop: 'var(--space-5)', overflowX: 'auto' }}>
                  <p style={{ fontSize: 'var(--text-xs)', fontWeight: 600, color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.04em', marginBottom: 'var(--space-3)' }}>
                    Recent Payments ({payments.length})
                  </p>
                  <table className='history-table'>
                    <thead>
                      <tr>
                        <th>Date</th>
                        <th>Amount</th>
                        <th>Method</th>
                        <th>Reference</th>
                        <th>Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {payments.map((p) => (
                        <tr key={p.id}>
                          <td style={{ whiteSpace: 'nowrap' }}>{formatDate(p.payment_date)}</td>
                          <td style={{ color: 'var(--color-approved)', fontWeight: 600 }}>{formatINR(p.amount)}</td>
                          <td>{METHOD_LABEL[p.payment_mode] ?? p.payment_mode}</td>
                          <td>
                            <code style={{ fontSize: 'var(--text-xs)' }}>{p.reference_number ?? '—'}</code>
                          </td>
                          <td className='reason-cell'>{p.remarks ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Attachments */}
        {expense.attachments.length > 0 && (
          <div className='detail-section'>
            <div className='detail-section__header'>
              <span className='detail-section__title'>
                Supplier Bills &amp; Attachments ({expense.attachments.length})
              </span>
            </div>
            <div className='detail-section__body'>
              {downloadError && (
                <div style={{
                  color: 'var(--color-rejected)',
                  fontSize: 'var(--text-sm)',
                  padding: 'var(--space-3)',
                  background: 'var(--color-rejected-bg)',
                  borderRadius: 'var(--radius-sm)',
                  marginBottom: 'var(--space-4)',
                }}>
                  {downloadError}
                </div>
              )}
              <div className='attachment-list'>
                {expense.attachments.map((att) => (
                  <div key={att.id} className='attachment-item'>
                    <div className='attachment-item__info'>
                      <span className='attachment-item__icon'>{attachmentFileIcon(att.mime_type)}</span>
                      <div>
                        <div className='attachment-item__name'>{att.original_filename}</div>
                        <div className='attachment-item__size'>
                          {formatAttachmentSize(att.file_size_bytes)} · {formatDate(att.uploaded_at)}
                        </div>
                      </div>
                    </div>
                    <Button
                      variant='secondary'
                      size='sm'
                      disabled={downloadingId === att.id}
                      onClick={() => void handleDownload(att)}
                    >
                      {downloadingId === att.id ? <Spinner size={14} /> : 'Download'}
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Approval History */}
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>
              Approval History ({history.length})
            </span>
          </div>
          <div style={{ overflowX: 'auto' }}>
            {history.length === 0 ? (
              <p style={{ padding: 'var(--space-5) var(--space-6)', color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>
                No approval events yet.
              </p>
            ) : (
              <table className='history-table'>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Admin</th>
                    <th>Decision</th>
                    <th>Reason / Note</th>
                  </tr>
                </thead>
                <tbody>
                  {history.map((ev) => {
                    const admin = users.find((u) => u.id === ev.admin_id);
                    return (
                      <tr key={ev.id}>
                        <td style={{ whiteSpace: 'nowrap' }}>{formatDate(ev.created_at)}</td>
                        <td>{admin ? admin.full_name : 'Admin #' + ev.admin_id}</td>
                        <td>
                          <span style={{ color: decisionColor[ev.decision] ?? 'inherit', fontWeight: 600 }}>
                            {DECISION_LABEL[ev.decision] ?? ev.decision}
                          </span>
                        </td>
                        <td className='reason-cell'>
                          {ev.reason
                            ? ev.reason
                            : ev.payment_amount
                              ? 'Initial payment: ' + formatINR(ev.payment_amount) + ' (' + (ev.payment_mode ?? '') + ')'
                              : '—'}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      </div>

      {/* Approve modal — with optional initial payment */}
      <Modal
        open={approveOpen}
        onClose={() => setApproveOpen(false)}
        title='Approve Expense'
        width='520px'
        footer={
          <>
            <Button variant='ghost' onClick={() => setApproveOpen(false)} disabled={approving}>
              Cancel
            </Button>
            <Button onClick={() => void handleApprove()} disabled={approving}>
              {approving ? <><Spinner size={14} /> Approving…</> : 'Approve'}
            </Button>
          </>
        }
      >
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginBottom: 'var(--space-4)' }}>
          Approve <strong>{expense.expense_number}</strong> ({formatINR(expense.total_amount)}) for payment? This cannot be undone.
        </p>

        <label style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-3)', fontSize: 'var(--text-sm)', cursor: 'pointer', marginBottom: 'var(--space-5)', userSelect: 'none' }}>
          <input
            type='checkbox'
            checked={includeInitialPayment}
            onChange={(e) => {
              setIncludeInitialPayment(e.target.checked);
              setInitAmountErr('');
            }}
          />
          Record an initial payment at the time of approval
        </label>

        {includeInitialPayment && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-4)', paddingTop: 'var(--space-2)', borderTop: '1px solid var(--color-border)' }}>
            <FormField id='init-amount' label='Initial Payment Amount (₹)' required error={initAmountErr}>
              <input
                type='number'
                className='form-input'
                value={initAmount}
                onChange={(e) => { setInitAmount(e.target.value); setInitAmountErr(''); }}
                placeholder='0.00'
                min='0.01'
                step='0.01'
              />
            </FormField>
            <FormField id='init-method' label='Payment Method' required>
              <select
                className='form-input form-select'
                value={initMethod}
                onChange={(e) => setInitMethod(e.target.value)}
              >
                {PAYMENT_METHODS.map((m) => (
                  <option key={m.value} value={m.value}>{m.label}</option>
                ))}
              </select>
            </FormField>
            <FormField id='init-ref' label='Reference Number'>
              <input
                type='text'
                className='form-input'
                value={initRef}
                onChange={(e) => setInitRef(e.target.value)}
                placeholder='e.g. TXN-12345'
                maxLength={150}
              />
            </FormField>
            <FormField id='init-notes' label='Notes'>
              <input
                type='text'
                className='form-input'
                value={initNotes}
                onChange={(e) => setInitNotes(e.target.value)}
                placeholder='Optional payment note'
                maxLength={250}
              />
            </FormField>
          </div>
        )}
      </Modal>

      {/* Return modal */}
      <Modal
        open={returnOpen}
        onClose={() => { setReturnOpen(false); setReturnReasonErr(''); }}
        title='Return Expense'
        width='480px'
        footer={
          <>
            <Button variant='ghost' onClick={() => { setReturnOpen(false); setReturnReasonErr(''); }} disabled={returning}>
              Cancel
            </Button>
            <Button variant='secondary' onClick={() => void handleReturn()} disabled={returning}>
              {returning ? <><Spinner size={14} /> Returning…</> : 'Return to Operator'}
            </Button>
          </>
        }
      >
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginBottom: 'var(--space-4)' }}>
          Explain what needs to be corrected. The operator will see this reason.
        </p>
        <FormField id='return-reason' label='Return Reason' required error={returnReasonErr}>
          <textarea
            className='form-input'
            value={returnReason}
            onChange={(e) => { setReturnReason(e.target.value); setReturnReasonErr(''); }}
            placeholder='Describe the issue that needs to be corrected…'
            style={{ minHeight: 100 }}
            aria-invalid={!!returnReasonErr}
          />
        </FormField>
      </Modal>

      {/* Reject modal */}
      <Modal
        open={rejectOpen}
        onClose={() => { setRejectOpen(false); setRejectReasonErr(''); }}
        title='Confirm Rejection'
        width='480px'
        footer={
          <>
            <Button variant='ghost' onClick={() => { setRejectOpen(false); setRejectReasonErr(''); }} disabled={rejecting}>
              Cancel
            </Button>
            <Button variant='danger' onClick={() => void handleReject()} disabled={rejecting}>
              {rejecting ? <><Spinner size={14} /> Rejecting…</> : 'Reject Expense'}
            </Button>
          </>
        }
      >
        <p style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)', marginBottom: 'var(--space-4)' }}>
          Rejecting is permanent. The operator cannot edit or resubmit this expense.
        </p>
        <FormField id='reject-reason' label='Rejection Reason' required error={rejectReasonErr}>
          <textarea
            className='form-input'
            value={rejectReason}
            onChange={(e) => { setRejectReason(e.target.value); setRejectReasonErr(''); }}
            placeholder='Describe why this expense is being rejected…'
            style={{ minHeight: 100 }}
            aria-invalid={!!rejectReasonErr}
          />
        </FormField>
      </Modal>
    </div>
  );
}
