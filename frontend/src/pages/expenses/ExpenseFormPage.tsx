/**
 * ExpenseFormPage — Create or Edit an expense.
 *
 * Mode is determined by the URL:
 *   /operator/my-expenses/new      → create
 *   /operator/my-expenses/:id/edit → edit (DRAFT or RETURNED only)
 *
 * Rules enforced on the frontend (backend re-enforces all of them):
 *  - Only assigned active sites for operator.
 *  - Only active suppliers and categories.
 *  - Quantity > 0, unit_price >= 0.
 *  - At least one line item.
 *  - Cannot edit SUBMITTED / APPROVED / REJECTED expenses.
 *  - Total is always taken from the server response.
 */

import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  ErrorBanner,
  FormField,
  PageHeader,
  Spinner,
} from '../../components';
import { listSites } from '../../api/siteApi';
import { listSuppliers } from '../../api/supplierApi';
import { listCategories } from '../../api/categoryApi';
import { createExpense, getExpense, updateExpense } from '../../api/expenseApi';
import type { SiteOut, SupplierOut, CategoryOut } from '../../types/models';
import type {
  ExpenseItemIn,
  OperatorExpenseOut,
} from '../../types/expenses';
import { formatINR } from '../../types/models';
import './ExpenseFormPage.css';

interface LineItemDraft {
  _key: string;
  item_name: string;
  unit: string;
  quantity: string;
  unit_price: string;
  // errors
  err_item_name?: string;
  err_unit?: string;
  err_quantity?: string;
  err_unit_price?: string;
}

function newLineItem(): LineItemDraft {
  return {
    _key: Math.random().toString(36).slice(2),
    item_name: '',
    unit: '',
    quantity: '',
    unit_price: '',
  };
}

export function ExpenseFormPage() {
  const { id } = useParams<{ id?: string }>();
  const isEdit = !!id;
  const navigate = useNavigate();

  // ── reference data ──────────────────────────────────────────────────────────
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [refLoading, setRefLoading] = useState(true);
  const [refError, setRefError] = useState<string | null>(null);

  // ── form fields ─────────────────────────────────────────────────────────────
  const [siteId, setSiteId] = useState('');
  const [supplierId, setSupplierId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [invoiceDate, setInvoiceDate] = useState('');
  const [supplierInvoiceNumber, setSupplierInvoiceNumber] = useState('');
  const [notes, setNotes] = useState('');
  const [additionalCharges, setAdditionalCharges] = useState('0');
  const [items, setItems] = useState<LineItemDraft[]>([newLineItem()]);

  // ── existing expense data (edit mode) ───────────────────────────────────────
  const [existingExpense, setExistingExpense] = useState<OperatorExpenseOut | null>(null);
  const [loadedExpenseId, setLoadedExpenseId] = useState<string | null>(null);
  const [expenseError, setExpenseError] = useState<string | null>(null);

  // ── form-level errors ───────────────────────────────────────────────────────
  const [errSite, setErrSite] = useState('');
  const [errSupplier, setErrSupplier] = useState('');
  const [errCategory, setErrCategory] = useState('');
  const [errAdditionalCharges, setErrAdditionalCharges] = useState('');

  // ── submit state ────────────────────────────────────────────────────────────
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  // ── load reference data ─────────────────────────────────────────────────────
  useEffect(() => {
    let cancelled = false;
    Promise.all([listSites(), listSuppliers(), listCategories()])
      .then(([s, sup, cat]) => {
        if (cancelled) return;
        setSites(s.filter((x) => x.is_active));
        setSuppliers(sup.filter((x) => x.is_active));
        setCategories(cat.filter((x) => x.is_active));
        setRefLoading(false);
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setRefError(err instanceof Error ? err.message : 'Failed to load form data');
        setRefLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  // ── load existing expense (edit mode) ──────────────────────────────────────
  useEffect(() => {
    if (!isEdit || !id || !Number.isSafeInteger(Number(id)) || Number(id) <= 0) return;
    let cancelled = false;
    getExpense(Number(id))
      .then((expense) => {
        if (cancelled) return;
        setExpenseError(null);
        if (
          expense.approval_status !== 'DRAFT' &&
          expense.approval_status !== 'RETURNED'
        ) {
          setExpenseError(
            `Cannot edit an expense with status ${expense.approval_status}.`
          );
          return;
        }
        setExistingExpense(expense);
        setSiteId(String(expense.site_id));
        setSupplierId(String(expense.supplier_id));
        setCategoryId(String(expense.category_id));
        setInvoiceDate(expense.invoice_date ?? '');
        setSupplierInvoiceNumber(expense.supplier_invoice_number ?? '');
        setNotes(expense.notes ?? '');
        setAdditionalCharges(String(expense.additional_charges));
        setItems(
          expense.items.length > 0
            ? expense.items.map((it) => ({
                _key: String(it.id),
                item_name: it.item_name,
                unit: it.unit,
                quantity: String(it.quantity),
                unit_price: String(it.unit_price),
              }))
            : [newLineItem()]
        );
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        setExpenseError(err instanceof Error ? err.message : 'Failed to load expense');
      })
      .finally(() => {
        if (!cancelled) setLoadedExpenseId(id);
      });
    return () => { cancelled = true; };
  }, [isEdit, id]);

  // ── line item helpers ───────────────────────────────────────────────────────
  function updateItem(key: string, field: keyof LineItemDraft, value: string) {
    setItems((prev) =>
      prev.map((it) => (it._key === key ? { ...it, [field]: value } : it))
    );
  }

  function addItem() {
    setItems((prev) => [...prev, newLineItem()]);
  }

  function removeItem(key: string) {
    setItems((prev) => {
      if (prev.length <= 1) return prev; // keep at least one row
      return prev.filter((it) => it._key !== key);
    });
  }

  // ── validation ──────────────────────────────────────────────────────────────
  function validateItems(): boolean {
    const validatedItems = items.map((item) => {
      const quantity = Number(item.quantity);
      const unitPrice = Number(item.unit_price);
      return {
        ...item,
        err_item_name: item.item_name.trim() ? undefined : 'Required',
        err_unit: item.unit.trim() ? undefined : 'Required',
        err_quantity:
          item.quantity.trim() && Number.isFinite(quantity) && quantity > 0
            ? undefined
            : 'Must be > 0',
        err_unit_price:
          item.unit_price.trim() && Number.isFinite(unitPrice) && unitPrice >= 0
            ? undefined
            : 'Must be ≥ 0',
      };
    });
    setItems(validatedItems);
    return validatedItems.every((item) =>
      !item.err_item_name &&
      !item.err_unit &&
      !item.err_quantity &&
      !item.err_unit_price
    );
  }

  function validate(): boolean {
    let valid = true;
    if (!siteId) { setErrSite('Site is required'); valid = false; } else setErrSite('');
    if (!supplierId) { setErrSupplier('Supplier is required'); valid = false; } else setErrSupplier('');
    if (!categoryId) { setErrCategory('Category is required'); valid = false; } else setErrCategory('');
    const charges = Number(additionalCharges);
    if (additionalCharges.trim() && (!Number.isFinite(charges) || charges < 0)) {
      setErrAdditionalCharges('Must be ≥ 0');
      valid = false;
    } else {
      setErrAdditionalCharges('');
    }
    if (!validateItems()) valid = false;
    return valid;
  }

  // ── submit ──────────────────────────────────────────────────────────────────
  async function handleSave() {
    if (!validate()) return;
    setSubmitting(true);
    setSubmitError(null);

    const itemPayload: ExpenseItemIn[] = items.map((it) => ({
      item_name: it.item_name.trim(),
      unit: it.unit.trim(),
      quantity: it.quantity,
      unit_price: it.unit_price,
    }));

    try {
      if (isEdit && id) {
        await updateExpense(Number(id), {
          supplier_id: Number(supplierId),
          category_id: Number(categoryId),
          invoice_date: invoiceDate || null,
          supplier_invoice_number: supplierInvoiceNumber.trim() || null,
          notes: notes.trim() || null,
          additional_charges: additionalCharges.trim() || '0',
          items: itemPayload,
        });
        navigate(`/operator/my-expenses/${id}`);
      } else {
        const created = await createExpense({
          site_id: Number(siteId),
          supplier_id: Number(supplierId),
          category_id: Number(categoryId),
          invoice_date: invoiceDate || null,
          supplier_invoice_number: supplierInvoiceNumber.trim() || null,
          notes: notes.trim() || null,
          additional_charges: additionalCharges.trim() || '0',
          items: itemPayload,
        });
        navigate(`/operator/my-expenses/${created.id}`);
      }
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Save failed');
    } finally {
      setSubmitting(false);
    }
  }

  // ── loading / error states ──────────────────────────────────────────────────
  const invalidExpenseId =
    isEdit && (!id || !Number.isSafeInteger(Number(id)) || Number(id) <= 0);
  if (invalidExpenseId) {
    return <ErrorBanner message='Invalid expense ID.' />;
  }

  if (refLoading || (isEdit && loadedExpenseId !== id)) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}>
        <Spinner size={40} />
      </div>
    );
  }

  if (refError) return <ErrorBanner message={refError} />;
  if (expenseError) return <ErrorBanner message={expenseError} />;

  const returnEvent =
    existingExpense?.approval_status === 'RETURNED'
      ? existingExpense
      : null;

  return (
    <div className='mgmt-page'>
      <PageHeader
        title={isEdit ? 'Edit Expense' : 'New Expense'}
        subtitle={
          isEdit && existingExpense
            ? `${existingExpense.expense_number} — ${existingExpense.approval_status}`
            : 'Fill in the details below and save as draft'
        }
        actions={
          <Button variant='ghost' onClick={() => navigate(-1)}>
            ← Back
          </Button>
        }
      />

      {/* Return reason banner */}
      {returnEvent && (
        <div className='return-reason-banner'>
          <span className='return-reason-banner__icon'>⚠</span>
          <div className='return-reason-banner__text'>
            <strong>Expense returned for correction</strong>
            <span>Please review and address the issue before resubmitting.</span>
          </div>
        </div>
      )}

      <div className='expense-form'>
        {submitError && <ErrorBanner message={submitError} />}

        {/* ── Core fields ──────────────────────────────────────────────── */}
        <div className='expense-form__section'>
          <div className='expense-form__section-header'>
            <span className='expense-form__section-title'>Expense Details</span>
          </div>
          <div className='expense-form__section-body'>
            <div className='expense-form__grid'>
              {/* Site — disabled in edit mode (backend rejects site changes) */}
              <FormField id='ef-site' label='Site' required error={errSite}>
                <select
                  className='form-select'
                  value={siteId}
                  onChange={(e) => { setSiteId(e.target.value); setErrSite(''); }}
                  disabled={isEdit}
                  aria-invalid={!!errSite}
                  aria-describedby={errSite ? 'ef-site-error' : undefined}
                >
                  <option value=''>Select a site...</option>
                  {sites.map((s) => (
                    <option key={s.id} value={String(s.id)}>
                      {s.site_code} — {s.name}
                    </option>
                  ))}
                </select>
              </FormField>

              {/* Supplier */}
              <FormField id='ef-supplier' label='Supplier' required error={errSupplier}>
                <select
                  className='form-select'
                  value={supplierId}
                  onChange={(e) => { setSupplierId(e.target.value); setErrSupplier(''); }}
                  aria-invalid={!!errSupplier}
                >
                  <option value=''>Select a supplier...</option>
                  {suppliers.map((s) => (
                    <option key={s.id} value={String(s.id)}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </FormField>

              {/* Category */}
              <FormField id='ef-category' label='Expense Category' required error={errCategory}>
                <select
                  className='form-select'
                  value={categoryId}
                  onChange={(e) => { setCategoryId(e.target.value); setErrCategory(''); }}
                  aria-invalid={!!errCategory}
                >
                  <option value=''>Select a category...</option>
                  {categories.map((c) => (
                    <option key={c.id} value={String(c.id)}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </FormField>

              {/* Invoice date */}
              <FormField id='ef-date' label='Invoice Date'>
                <input
                  className='form-input'
                  type='date'
                  value={invoiceDate}
                  onChange={(e) => setInvoiceDate(e.target.value)}
                />
              </FormField>

              {/* Supplier invoice number */}
              <FormField id='ef-inv-num' label='Supplier Invoice No.'>
                <input
                  className='form-input'
                  value={supplierInvoiceNumber}
                  onChange={(e) => setSupplierInvoiceNumber(e.target.value)}
                  placeholder='Optional'
                />
              </FormField>

              {/* Additional charges */}
              <FormField id='ef-addl' label='Additional Charges (₹)' error={errAdditionalCharges}>
                <input
                  className='form-input'
                  type='number'
                  min='0'
                  step='0.01'
                  value={additionalCharges}
                  onChange={(e) => {
                    setAdditionalCharges(e.target.value);
                    setErrAdditionalCharges('');
                  }}
                />
              </FormField>
            </div>

            {/* Notes — full width */}
            <FormField id='ef-notes' label='Description / Notes'>
              <textarea
                className='form-input'
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder='Describe what this expense covers...'
              />
            </FormField>
          </div>
        </div>

        {/* ── Line items ──────────────────────────────────────────────── */}
        <div className='expense-form__section'>
          <div className='expense-form__section-header'>
            <span className='expense-form__section-title'>Line Items</span>
            <Button size='sm' onClick={addItem} type='button'>
              + Add Item
            </Button>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table className='line-items-table'>
              <thead>
                <tr>
                  <th style={{ minWidth: 180 }}>Item Name *</th>
                  <th style={{ minWidth: 100 }}>Unit *</th>
                  <th style={{ minWidth: 100 }}>Quantity *</th>
                  <th style={{ minWidth: 120 }}>Unit Price (₹) *</th>
                  <th style={{ minWidth: 110 }}>Line Total</th>
                  <th style={{ width: 40 }}></th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => {
                  const qty = Number(item.quantity);
                  const price = Number(item.unit_price);
                  const lineTotal =
                    !isNaN(qty) && !isNaN(price) ? qty * price : 0;

                  return (
                    <tr key={item._key}>
                      <td>
                        <input
                          className='form-input'
                          value={item.item_name}
                          onChange={(e) => updateItem(item._key, 'item_name', e.target.value)}
                          placeholder='e.g. Cement bags'
                          aria-label='Item name'
                          aria-invalid={!!item.err_item_name}
                        />
                        {item.err_item_name && (
                          <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-xs)', marginTop: 2 }}>
                            {item.err_item_name}
                          </p>
                        )}
                      </td>
                      <td>
                        <input
                          className='form-input'
                          value={item.unit}
                          onChange={(e) => updateItem(item._key, 'unit', e.target.value)}
                          placeholder='e.g. bags'
                          aria-label='Unit'
                          aria-invalid={!!item.err_unit}
                        />
                        {item.err_unit && (
                          <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-xs)', marginTop: 2 }}>
                            {item.err_unit}
                          </p>
                        )}
                      </td>
                      <td>
                        <input
                          className='form-input'
                          type='number'
                          min='0.01'
                          step='0.01'
                          value={item.quantity}
                          onChange={(e) => updateItem(item._key, 'quantity', e.target.value)}
                          aria-label='Quantity'
                          aria-invalid={!!item.err_quantity}
                        />
                        {item.err_quantity && (
                          <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-xs)', marginTop: 2 }}>
                            {item.err_quantity}
                          </p>
                        )}
                      </td>
                      <td>
                        <input
                          className='form-input'
                          type='number'
                          min='0'
                          step='0.01'
                          value={item.unit_price}
                          onChange={(e) => updateItem(item._key, 'unit_price', e.target.value)}
                          aria-label='Unit price'
                          aria-invalid={!!item.err_unit_price}
                        />
                        {item.err_unit_price && (
                          <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-xs)', marginTop: 2 }}>
                            {item.err_unit_price}
                          </p>
                        )}
                      </td>
                      <td className='line-total'>{formatINR(lineTotal)}</td>
                      <td>
                        <button
                          type='button'
                          className='remove-btn'
                          onClick={() => removeItem(item._key)}
                          disabled={items.length === 1}
                          aria-label='Remove line item'
                        >
                          ✕
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Totals — display-only, server is authoritative */}
          <div className='expense-form__totals'>
            <div className='totals-row'>
              <span className='totals-row__label'>Subtotal (indicative)</span>
              <span className='totals-row__value'>
                {formatINR(
                  items.reduce((acc, it) => {
                    const q = Number(it.quantity);
                    const p = Number(it.unit_price);
                    return acc + (isNaN(q) || isNaN(p) ? 0 : q * p);
                  }, 0)
                )}
              </span>
            </div>
            {Number(additionalCharges) > 0 && (
              <div className='totals-row'>
                <span className='totals-row__label'>Additional charges</span>
                <span className='totals-row__value'>{formatINR(additionalCharges)}</span>
              </div>
            )}
            <div className='totals-row totals-row--total'>
              <span className='totals-row__label'>
                {existingExpense ? 'Server Total' : 'Est. Total'}
              </span>
              <span className='totals-row__value'>
                {existingExpense
                  ? formatINR(existingExpense.total_amount)
                  : formatINR(
                      items.reduce((acc, it) => {
                        const q = Number(it.quantity);
                        const p = Number(it.unit_price);
                        return acc + (isNaN(q) || isNaN(p) ? 0 : q * p);
                      }, 0) + (Number(additionalCharges) || 0)
                    )}
              </span>
            </div>
            {existingExpense && (
              <p style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
                Server total shown. It will refresh after saving.
              </p>
            )}
          </div>
        </div>

        {/* ── Actions ──────────────────────────────────────────────────── */}
        <div className='expense-form__actions'>
          <Button variant='ghost' onClick={() => navigate(-1)} disabled={submitting}>
            Cancel
          </Button>
          <Button onClick={handleSave} disabled={submitting}>
            {submitting ? (
              <>
                <Spinner size={14} /> Saving…
              </>
            ) : isEdit ? (
              'Save Changes'
            ) : (
              'Save as Draft'
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}
