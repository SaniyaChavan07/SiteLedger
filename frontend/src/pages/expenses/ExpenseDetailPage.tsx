/**
 * ExpenseDetailPage — Operator view of a single expense.
 *
 * Shows:
 *  - Expense metadata, line items, server total.
 *  - Approval status and return/rejection reasons.
 *  - Attached invoices (upload + download).
 *  - Submit action for DRAFT / RETURNED expenses.
 *  - Edit link for DRAFT / RETURNED expenses.
 *
 * Payment fields are intentionally absent — Operators must never see them.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  ConfirmDialog,
  ErrorBanner,
  PageHeader,
  Spinner,
  StatusBadge,
} from '../../components';
import type { ExpenseStatus } from '../../components';
import { getExpense, submitExpense, uploadAttachment, downloadAttachment } from '../../api/expenseApi';
import { listSuppliers } from '../../api/supplierApi';
import { listCategories } from '../../api/categoryApi';
import { listSites } from '../../api/siteApi';
import type { OperatorExpenseOut, AttachmentOut } from '../../types/expenses';
import type { SupplierOut, CategoryOut, SiteOut } from '../../types/models';
import { formatINR, formatDate } from '../../types/models';
import {
  attachmentFileIcon,
  formatAttachmentSize,
  getAttachmentFileError,
} from './expenseHelpers';
import './ExpenseDetailPage.css';
import '../ManagementPage.css';

const EDITABLE_STATUSES = ['DRAFT', 'RETURNED'];
const SUBMITTABLE_STATUSES = ['DRAFT', 'RETURNED'];

export function ExpenseDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const expenseId = Number(id);
  const validExpenseId = Number.isSafeInteger(expenseId) && expenseId > 0;

  const [expense, setExpense] = useState<OperatorExpenseOut | null>(null);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadedExpenseId, setLoadedExpenseId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRequestId = useRef(0);

  // Submit
  const [submitOpen, setSubmitOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  // Upload
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Download
  const [downloadingId, setDownloadingId] = useState<number | null>(null);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const fetchExpenseData = useCallback(
    () => Promise.all([
      getExpense(expenseId),
      listSuppliers(),
      listCategories(),
      listSites(),
    ]),
    [expenseId]
  );

  const applyExpenseData = useCallback(
    ([exp, sups, cats, sts]: Awaited<ReturnType<typeof fetchExpenseData>>) => {
      setExpense(exp);
      setSuppliers(sups);
      setCategories(cats);
      setSites(sts);
      setError(null);
      setLoading(false);
      setLoadedExpenseId(expenseId);
    },
    [expenseId]
  );

  const loadExpense = useCallback(async () => {
    if (!validExpenseId) return;
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError(null);
    try {
      const data = await fetchExpenseData();
      if (requestId === loadRequestId.current) applyExpenseData(data);
    } catch (err) {
      if (requestId === loadRequestId.current) {
        setError(err instanceof Error ? err.message : 'Failed to load expense');
        setLoading(false);
        setLoadedExpenseId(expenseId);
      }
    }
  }, [applyExpenseData, expenseId, fetchExpenseData, validExpenseId]);

  useEffect(() => {
    if (!validExpenseId) return;
    const requestId = ++loadRequestId.current;
    fetchExpenseData()
      .then((data) => {
        if (requestId === loadRequestId.current) applyExpenseData(data);
      })
      .catch((err: unknown) => {
        if (requestId === loadRequestId.current) {
          setError(err instanceof Error ? err.message : 'Failed to load expense');
          setLoading(false);
          setLoadedExpenseId(expenseId);
        }
      });
    return () => { loadRequestId.current += 1; };
  }, [applyExpenseData, expenseId, fetchExpenseData, validExpenseId]);

  async function handleSubmit() {
    setSubmitting(true);
    try {
      await submitExpense(expenseId);
      setSubmitOpen(false);
      setSubmitSuccess(true);
      await loadExpense();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Submission failed');
      setSubmitOpen(false);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!e.target.files) return;
    // Reset input so the same file can be re-selected after a failure
    e.target.value = '';

    if (!file) return;

    setUploadError(null);

    const fileError = getAttachmentFileError(file);
    if (fileError) {
      setUploadError(fileError);
      return;
    }

    setUploading(true);
    try {
      await uploadAttachment(expenseId, file);
      await loadExpense();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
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

  if (!validExpenseId) {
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
    return <ErrorBanner message={error} onRetry={loadExpense} />;
  }
  if (!expense) return null;

  const canEdit = EDITABLE_STATUSES.includes(expense.approval_status);
  const canSubmit = SUBMITTABLE_STATUSES.includes(expense.approval_status);
  const isReturned = expense.approval_status === 'RETURNED';

  const site = sites.find((s) => s.id === expense.site_id);
  const supplier = suppliers.find((s) => s.id === expense.supplier_id);
  const category = categories.find((c) => c.id === expense.category_id);

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={expense.expense_number}
        subtitle={expense.notes ?? 'Expense detail'}
        actions={
          <div style={{ display: 'flex', gap: 'var(--space-3)' }}>
            <Button variant='ghost' onClick={() => navigate(-1)}>← Back</Button>
            {canEdit && (
              <Button variant='secondary' onClick={() => navigate(`/operator/my-expenses/${expense.id}/edit`)}>
                Edit
              </Button>
            )}
            {canSubmit && (
              <Button
                onClick={() => setSubmitOpen(true)}
                disabled={expense.items.length === 0}
              >
                Submit for Approval
              </Button>
            )}
          </div>
        }
      />

      {error && <ErrorBanner message={error} />}

      {submitSuccess && (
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
        >
          ✓ Expense submitted successfully for admin review.
        </div>
      )}

      {/* Return reason */}
      {isReturned && (
        <div className='return-reason-banner' style={{
          display: 'flex', gap: 'var(--space-3)', padding: 'var(--space-4) var(--space-5)',
          background: 'var(--color-returned-bg)', border: '1px solid var(--color-returned)',
          borderRadius: 'var(--radius-md)', color: 'var(--color-returned)', fontSize: 'var(--text-sm)'
        }}>
          <span>⚠</span>
          <div>
            <strong style={{ display: 'block', marginBottom: 4 }}>Returned for correction</strong>
            <span>Please fix the issues and resubmit.</span>
          </div>
        </div>
      )}

      <div className='expense-detail'>
        {/* ── Overview card ───────────────────────────────────────────── */}
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>Overview</span>
            <StatusBadge status={expense.approval_status as ExpenseStatus} />
          </div>
          <div className='detail-section__body'>
            <div className='expense-detail__meta-grid'>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site</span>
                <span className='expense-detail__meta-value'>
                  {site ? `${site.site_code} — ${site.name}` : `Site #${expense.site_id}`}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Supplier</span>
                <span className='expense-detail__meta-value'>
                  {supplier?.name ?? `Supplier #${expense.supplier_id}`}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Category</span>
                <span className='expense-detail__meta-value'>
                  {category?.name ?? `Category #${expense.category_id}`}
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
                <span className='expense-detail__meta-label'>Created</span>
                <span className='expense-detail__meta-value'>
                  {formatDate(expense.created_at)}
                </span>
              </div>
              {expense.submitted_at && (
                <div className='expense-detail__meta-item'>
                  <span className='expense-detail__meta-label'>Submitted</span>
                  <span className='expense-detail__meta-value'>
                    {formatDate(expense.submitted_at)}
                  </span>
                </div>
              )}
            </div>
            {expense.notes && (
              <p style={{ marginTop: 'var(--space-4)', fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
                {expense.notes}
              </p>
            )}
          </div>
        </div>

        {/* ── Line items ───────────────────────────────────────────────── */}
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
          {/* Totals — always from server */}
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

        {/* ── Attachments ─────────────────────────────────────────────── */}
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>
              Invoices &amp; Attachments ({expense.attachments.length})
            </span>
          </div>
          <div className='detail-section__body'>
            {uploadError && (
              <div
                style={{
                  color: 'var(--color-rejected)',
                  fontSize: 'var(--text-sm)',
                  padding: 'var(--space-3)',
                  background: 'var(--color-rejected-bg)',
                  borderRadius: 'var(--radius-sm)',
                  marginBottom: 'var(--space-4)',
                }}
              >
                {uploadError}
              </div>
            )}
            {downloadError && (
              <div
                style={{
                  color: 'var(--color-rejected)',
                  fontSize: 'var(--text-sm)',
                  padding: 'var(--space-3)',
                  background: 'var(--color-rejected-bg)',
                  borderRadius: 'var(--radius-sm)',
                  marginBottom: 'var(--space-4)',
                }}
              >
                {downloadError}
              </div>
            )}

            {expense.attachments.length > 0 && (
              <div className='attachment-list' style={{ marginBottom: 'var(--space-4)' }}>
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
            )}

            {/* Upload zone — available for editable expenses */}
            {canEdit && (
              <>
                <div
                  className='upload-zone'
                  onClick={() => fileInputRef.current?.click()}
                  role='button'
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click();
                  }}
                  aria-label='Upload invoice'
                >
                  {uploading ? (
                    <>
                      <Spinner size={24} />
                      <span className='upload-zone__label'>Uploading…</span>
                    </>
                  ) : (
                    <>
                      <span style={{ fontSize: '2rem' }}>⬆</span>
                      <span className='upload-zone__label'>
                        Click to upload an invoice
                      </span>
                      <span className='upload-zone__sub'>PDF, JPEG or PNG · size limit applies</span>
                    </>
                  )}
                </div>
                <input
                  ref={fileInputRef}
                  type='file'
                  accept='.pdf,.jpg,.jpeg,.png'
                  style={{ display: 'none' }}
                  onChange={handleFileSelect}
                  aria-label='File input'
                  data-testid='file-input'
                />
              </>
            )}
          </div>
        </div>
      </div>

      {/* Submit confirmation */}
      <ConfirmDialog
        open={submitOpen}
        onClose={() => setSubmitOpen(false)}
        onConfirm={() => void handleSubmit()}
        title='Submit Expense'
        message={`Submit ${expense.expense_number} (${formatINR(expense.total_amount)}) for admin approval? You will not be able to edit it after submission.`}
        confirmLabel='Submit'
        confirmVariant='primary'
        loading={submitting}
      />
    </div>
  );
}
