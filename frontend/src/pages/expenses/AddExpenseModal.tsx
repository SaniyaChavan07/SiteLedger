import { useEffect, useState } from 'react';
import { listSuppliers } from '../../api/supplierApi';
import { listCategories } from '../../api/categoryApi';
import { createExpense, downloadExpenseInvoice } from '../../api/expenseApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { CategoryOut, SiteOut, SupplierOut } from '../../types/models';
import type { ExpenseItemIn } from '../../types/expenses';
import { AddSupplierModal } from './AddSupplierModal';

interface Props {
  site: SiteOut;
  onClose: () => void;
  onSuccess: () => void;
}

export function AddExpenseModal({ site, onClose, onSuccess }: Props) {
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [supplierId, setSupplierId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [expenseDate, setExpenseDate] = useState(new Date().toISOString().slice(0, 10));
  const [description, setDescription] = useState('');
  const [supplierInvoice, setSupplierInvoice] = useState('');
  const [recipientName, setRecipientName] = useState('');
  const [recipientAddress, setRecipientAddress] = useState('');
  const [recipientGstin, setRecipientGstin] = useState('');
  const [items, setItems] = useState<ExpenseItemIn[]>([{ item_name: '', unit: '', quantity: '1', unit_price: '0' }]);
  const [addSupplierOpen, setAddSupplierOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    void Promise.all([listSuppliers(), listCategories()]).then(([supplierList, categoryList]) => {
      setSuppliers(supplierList.filter((supplier) => supplier.is_active));
      setCategories(categoryList.filter((category) => category.is_active));
    }).catch((err: unknown) => setError(err instanceof Error ? err.message : 'Failed to load form data'));
  }, []);

  const indicativeTotal = items.reduce((sum, item) =>
    sum + (Number(item.quantity) || 0) * (Number(item.unit_price) || 0), 0);

  async function submit(event?: Pick<React.FormEvent, 'preventDefault'>) {
    event?.preventDefault();
    if (!supplierId || !categoryId) { setError('Supplier and category are required'); return; }
    if (items.length === 0 || items.some((item) => !item.item_name.trim() || !item.unit.trim() || Number(item.quantity) <= 0 || Number(item.unit_price) < 0)) {
      setError('Add at least one valid line item'); return;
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
        supplier_invoice_number: supplierInvoice || undefined,
        recipient_name: recipientName || undefined,
        recipient_address: recipientAddress || undefined,
        recipient_gstin: recipientGstin || undefined,
        items,
      });
      setSaved(true);
      try {
        await downloadExpenseInvoice(expense.id);
      } catch (invoiceError) {
        const detail = invoiceError instanceof Error ? invoiceError.message : 'Unknown error';
        setError(`Expense ${expense.expense_number} was saved, but its invoice could not be downloaded: ${detail}`);
        return;
      }
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save expense');
    } finally {
      setSubmitting(false);
    }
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
        <form onSubmit={(event) => void submit(event)} style={{ display: 'grid', gap: 'var(--space-4)' }}>
          {error && <p style={{ color: 'var(--color-rejected)' }}>{error}</p>}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))', gap: 'var(--space-4)' }}>
            <FormField id='expense-site' label='Site'><input className='form-input' value={`${site.name} (${site.site_code})`} readOnly /></FormField>
            <FormField id='expense-date' label='Expense Date'><input type='date' className='form-input' value={expenseDate} onChange={(e) => setExpenseDate(e.target.value)} /></FormField>
            <FormField id='expense-supplier' label='Supplier'>
              <select className='form-select' value={supplierId} onChange={(e) => e.target.value === '__add_new__' ? setAddSupplierOpen(true) : setSupplierId(e.target.value)}>
                <option value=''>Select supplier</option>
                {suppliers.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}
                <option value='__add_new__'>+ Add New Supplier</option>
              </select>
            </FormField>
            <FormField id='expense-category' label='Expense Category'><select className='form-select' value={categoryId} onChange={(e) => setCategoryId(e.target.value)}><option value=''>Select category</option>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></FormField>
          </div>
          <FormField id='expense-description' label='Description'><textarea className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} /></FormField>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 220px), 1fr))', gap: 'var(--space-4)' }}>
            <FormField id='expense-invoice' label='Supplier Invoice Number'><input className='form-input' value={supplierInvoice} onChange={(e) => setSupplierInvoice(e.target.value)} /></FormField>
            <FormField id='expense-recipient' label='Invoice To / Recipient Name'><input className='form-input' value={recipientName} onChange={(e) => setRecipientName(e.target.value)} /></FormField>
            <FormField id='expense-recipient-address' label='Recipient Address'><input className='form-input' value={recipientAddress} onChange={(e) => setRecipientAddress(e.target.value)} /></FormField>
            <FormField id='expense-recipient-gstin' label='Recipient GSTIN'><input className='form-input' value={recipientGstin} onChange={(e) => setRecipientGstin(e.target.value)} /></FormField>
          </div>
          <h3>Expense Line Items</h3>
          {items.map((item, index) => (
            <div key={index} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 100px), 1fr))', gap: 'var(--space-2)' }}>
              <input className='form-input' placeholder='Item name' value={item.item_name} onChange={(e) => setItems(items.map((row, i) => i === index ? { ...row, item_name: e.target.value } : row))} />
              <input className='form-input' placeholder='Unit' value={item.unit} onChange={(e) => setItems(items.map((row, i) => i === index ? { ...row, unit: e.target.value } : row))} />
              <input type='number' min='0.001' step='0.001' className='form-input' placeholder='Qty' value={item.quantity} onChange={(e) => setItems(items.map((row, i) => i === index ? { ...row, quantity: e.target.value } : row))} />
              <input type='number' min='0' step='0.01' className='form-input' placeholder='Rate' value={item.unit_price} onChange={(e) => setItems(items.map((row, i) => i === index ? { ...row, unit_price: e.target.value } : row))} />
              <Button variant='ghost' size='sm' onClick={() => setItems(items.filter((_, i) => i !== index))}>Remove</Button>
            </div>
          ))}
          <Button variant='secondary' size='sm' onClick={() => setItems([...items, { item_name: '', unit: '', quantity: '1', unit_price: '0' }])}>Add Line Item</Button>
          <strong>Indicative Total: ₹{indicativeTotal.toFixed(2)}</strong>
        </form>
      </Modal>
      {addSupplierOpen && <AddSupplierModal onClose={() => setAddSupplierOpen(false)} onCreated={(supplier) => { setSuppliers([...suppliers, supplier]); setSupplierId(String(supplier.id)); setAddSupplierOpen(false); }} />}
    </>
  );
}
