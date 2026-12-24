import { useEffect, useRef, useState } from 'react';
import { listSuppliers } from '../../api/supplierApi';
import { listCategories } from '../../api/categoryApi';
import { createExpense } from '../../api/expenseApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { CategoryOut, SiteOut, SupplierOut } from '../../types/models';
import type { ExpenseItemIn } from '../../types/expenses';
import { AddSupplierModal } from './AddSupplierModal';
import { AddCategoryModal } from './AddCategoryModal';

interface Props {
  site: SiteOut;
  onClose: () => void;
  onSuccess: () => void;
}

function generateInvoiceNumber(): string {
  const now = new Date();
  const yy = String(now.getFullYear()).slice(-2);
  const mm = String(now.getMonth() + 1).padStart(2, '0');
  const dd = String(now.getDate()).padStart(2, '0');
  const rand = String(Math.floor(Math.random() * 9000) + 1000);
  return `INV-${yy}${mm}${dd}-${rand}`;
}

export function AddExpenseModal({ site, onClose, onSuccess }: Props) {
  const formRef = useRef<HTMLDivElement>(null);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [supplierId, setSupplierId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [expenseDate, setExpenseDate] = useState(new Date().toISOString().slice(0, 10));
  const [description, setDescription] = useState('');
  const [supplierInvoice] = useState(generateInvoiceNumber());
  const [recipientName, setRecipientName] = useState('');
  const [recipientAddress, setRecipientAddress] = useState('');
  const [recipientGstin, setRecipientGstin] = useState('');
  const [items, setItems] = useState<ExpenseItemIn[]>([{ item_name: '', unit: '', quantity: '', unit_price: '' }]);
  const [addSupplierOpen, setAddSupplierOpen] = useState(false);
  const [addCategoryOpen, setAddCategoryOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    void Promise.all([listSuppliers(), listCategories()]).then(([supplierList, categoryList]) => {
      setSuppliers(supplierList.filter((s) => s.is_active));
      setCategories(categoryList.filter((c) => c.is_active));
    }).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load form data'));
  }, []);

  // Auto-fill supplier details when supplier is selected
  const selectedSupplier = suppliers.find((s) => String(s.id) === supplierId);
  useEffect(() => {
    if (selectedSupplier) {
      // eslint-disable-next-line react-hooks/set-state-in-effect
      setRecipientName(selectedSupplier.name);
      setRecipientAddress(selectedSupplier.address ?? '');
      setRecipientGstin(selectedSupplier.gstin ?? '');
    }
  }, [supplierId, selectedSupplier]);

  const indicativeTotal = items.reduce((sum, item) =>
    sum + (Number(item.quantity) || 1) * (Number(item.unit_price) || 0), 0);

  function scrollToTop() {
    formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function submit(event?: Pick<React.FormEvent, 'preventDefault'>) {
    event?.preventDefault();
    if (!supplierId || !categoryId) {
      setError('Supplier and category are required');
      scrollToTop();
      return;
    }
    const validItems = items.map((item) => ({
      ...item,
      item_name: item.item_name.trim() || 'Other',
      unit: item.unit ?? '',
      quantity: item.quantity.trim() !== '' ? item.quantity : '1',
      unit_price: item.unit_price.trim() !== '' ? item.unit_price : '0',
    }));
    if (validItems.some((item) => Number(item.quantity) <= 0 || Number(item.unit_price) < 0)) {
      setError('Quantity must be greater than zero and rate cannot be negative');
      scrollToTop();
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      const expense = await createExpense({
        site_id: site.id,
        supplier_id: Number(supplierId),
        category_id: Number(categoryId),
        invoice_date: expenseDate,
        notes: description || undefined,
        supplier_invoice_number: supplierInvoice,
        recipient_name: recipientName || undefined,
        recipient_address: recipientAddress || undefined,
        recipient_gstin: recipientGstin || undefined,
        items: validItems,
      });
      void expense; // used for side-effect only
      setSaved(true);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save expense');
      scrollToTop();
    } finally {
      setSubmitting(false);
    }
  }

  function updateItem(index: number, field: keyof ExpenseItemIn, value: string) {
    setItems(items.map((row, i) => i === index ? { ...row, [field]: value } : row));
  }

  return (
    <>
      <Modal open onClose={onClose} title='Add Expense' width='760px' footer={
        <>
          <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
          <Button variant='primary' onClick={() => void submit()} disabled={submitting || saved}>
            {submitting ? <><Spinner size={14} /> Saving...</> : saved ? 'Expense Saved' : 'Save Expense'}
          </Button>
        </>
      }>
        <div ref={formRef}>
          <form onSubmit={(e) => void submit(e)} style={{ display: 'grid', gap: 'var(--space-4)' }}>
            {error && (
              <p style={{ color: 'var(--color-rejected)', background: '#fff0f0', padding: 'var(--space-3)', borderRadius: 'var(--radius-sm)', fontSize: 'var(--text-sm)' }}>
                {error}
              </p>
            )}

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))', gap: 'var(--space-4)' }}>
              <FormField id='expense-site' label='Site'>
                <input className='form-input' value={`${site.name} (${site.site_code})`} readOnly />
              </FormField>
              <FormField id='expense-date' label='Expense Date'>
                <input type='date' className='form-input' value={expenseDate} onChange={(e) => setExpenseDate(e.target.value)} />
              </FormField>
              <FormField id='expense-invoice' label='Invoice Number'>
                <input className='form-input' value={supplierInvoice} readOnly />
              </FormField>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))', gap: 'var(--space-4)' }}>
              <FormField id='expense-supplier' label='Supplier'>
                <select
                  className='form-select'
                  value={supplierId}
                  onChange={(e) => e.target.value === '__add_new__' ? setAddSupplierOpen(true) : setSupplierId(e.target.value)}
                >
                  <option value=''>Select supplier</option>
                  {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  <option value='__add_new__'>+ Add New Supplier</option>
                </select>
              </FormField>
              <FormField id='expense-category' label='Expense Category'>
                <select
                  className='form-select'
                  value={categoryId}
                  onChange={(e) => e.target.value === '__add_new_cat__' ? setAddCategoryOpen(true) : setCategoryId(e.target.value)}
                >
                  <option value=''>Select category</option>
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  <option value='__add_new_cat__'>+ Add New Category</option>
                </select>
              </FormField>
            </div>

            {/* Supplier auto-filled details */}
            {selectedSupplier && (
              <div style={{ background: 'var(--color-bg)', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)', padding: 'var(--space-4)', fontSize: 'var(--text-sm)' }}>
                <strong style={{ display: 'block', marginBottom: 'var(--space-2)', color: 'var(--color-text-secondary)', fontSize: 'var(--text-xs)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
                  Invoice to
                </strong>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 'var(--space-3)' }}>
                  <div><span style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-xs)' }}>Name</span><br />{selectedSupplier.name}</div>
                  <div><span style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-xs)' }}>GSTIN</span><br />{selectedSupplier.gstin ?? '—'}</div>
                  <div><span style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-xs)' }}>Address</span><br />{selectedSupplier.address ?? '—'}</div>
                </div>
              </div>
            )}


            <FormField id='expense-description' label='Description / Notes'>
              <textarea className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} rows={2} placeholder='Optional notes' />
            </FormField>

            <div>
              <h3 style={{ fontSize: 'var(--text-sm)', fontWeight: 'var(--fw-semibold)', marginBottom: 'var(--space-3)' }}>
                Expense Line Items
              </h3>
              {items.map((item, index) => (
                <div key={index} style={{ display: 'grid', gridTemplateColumns: '2fr 1fr 1fr 1fr auto', gap: 'var(--space-2)', marginBottom: 'var(--space-2)', alignItems: 'center' }}>
                  <input
                    className='form-input'
                    placeholder='Item name'
                    value={item.item_name}
                    onChange={(e) => updateItem(index, 'item_name', e.target.value)}
                  />
                  <input
                    className='form-input'
                    placeholder='Unit (e.g. kg)'
                    value={item.unit}
                    onChange={(e) => updateItem(index, 'unit', e.target.value)}
                  />
                  <input
                    type='number'
                    className='form-input'
                    placeholder='Qty'
                    min='0'
                    step='1'
                    value={item.quantity}
                    onChange={(e) => updateItem(index, 'quantity', e.target.value)}
                  />
                  <input
                    type='number'
                    className='form-input'
                    placeholder='Rate (₹)'
                    min='0'
                    step='1'
                    value={item.unit_price}
                    onChange={(e) => updateItem(index, 'unit_price', e.target.value)}
                  />
                  <Button variant='ghost' size='sm' onClick={() => setItems(items.filter((_, i) => i !== index))}>✕</Button>
                </div>
              ))}
              <Button
                variant='secondary'
                size='sm'
                onClick={() => setItems((current) => [...current, { item_name: '', unit: '', quantity: '1', unit_price: '0' }])}
              >
                + Add Line Item
              </Button>
            </div>

            <div style={{ background: 'var(--color-bg)', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)', padding: 'var(--space-3) var(--space-4)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>Indicative Total</span>
              <strong style={{ fontSize: 'var(--text-base)' }}>
                ₹{new Intl.NumberFormat('en-IN', { minimumFractionDigits: 0, maximumFractionDigits: 0 }).format(indicativeTotal)}
              </strong>
            </div>
          </form>
        </div>
      </Modal>
      {addSupplierOpen && (
        <AddSupplierModal
          onClose={() => setAddSupplierOpen(false)}
          onCreated={(supplier) => {
            setSuppliers([...suppliers, supplier]);
            setSupplierId(String(supplier.id));
            setAddSupplierOpen(false);
          }}
        />
      )}
      {addCategoryOpen && (
        <AddCategoryModal
          onClose={() => setAddCategoryOpen(false)}
          onCreated={(category) => {
            setCategories([...categories, category]);
            setCategoryId(String(category.id));
            setAddCategoryOpen(false);
          }}
        />
      )}
    </>
  );
}
