import { useState } from 'react';
import { ApiError } from '../../api/apiClient';
import { downloadPaymentReceipt, recordPayment } from '../../api/expenseApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { AdminExpenseOut } from '../../types/expenses';

interface Props {
  expense: AdminExpenseOut;
  siteName: string;
  onClose: () => void;
  onSuccess: () => void;
}

export function RecordPaymentModal({ expense, siteName, onClose, onSuccess }: Props) {
  const [amount, setAmount] = useState('');
  const [paymentDate, setPaymentDate] = useState(new Date().toISOString().slice(0, 10));
  const [method, setMethod] = useState('BANK_TRANSFER');
  const [reference, setReference] = useState('');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [savedPaymentId, setSavedPaymentId] = useState<number | null>(null);

  async function downloadReceipt(paymentId: number) {
    try {
      await downloadPaymentReceipt(expense.id, paymentId);
      onSuccess();
    } catch (err) {
      const detail = err instanceof Error ? err.message : 'Unknown error';
      setError(`Payment was recorded, but its receipt could not be downloaded: ${detail}`);
    }
  }

  async function submit(event?: Pick<React.FormEvent, 'preventDefault'>) {
    event?.preventDefault();
    const value = Number(amount);
    if (!amount || value <= 0) { setError('Payment amount must be greater than zero'); return; }
    if (value > Number(expense.outstanding)) { setError(`Payment amount cannot exceed outstanding balance ${expense.outstanding}`); return; }
    setSubmitting(true);
    setError('');
    try {
      const payment = await recordPayment(expense.id, {
        amount, payment_method: method, payment_date: paymentDate,
        reference_number: reference || undefined, notes: notes || undefined,
      });
      setSavedPaymentId(payment.id);
      await downloadReceipt(payment.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : 'Failed to record payment');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open onClose={onClose} title='Record Payment' footer={
      <>
        <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
        {savedPaymentId !== null && <Button variant='secondary' onClick={() => void downloadReceipt(savedPaymentId)}>Download Receipt</Button>}
        <Button variant='primary' onClick={() => void submit()} disabled={submitting || savedPaymentId !== null}>
          {submitting ? <><Spinner size={14} /> Saving...</> : savedPaymentId !== null ? 'Payment Recorded' : 'Record Payment'}
        </Button>
      </>
    }>
      <form onSubmit={(event) => void submit(event)} style={{ display: 'grid', gap: 'var(--space-4)' }}>
        {error && <p style={{ color: 'var(--color-rejected)' }}>{error}</p>}
        <FormField id='payment-expense' label='Expense ID'><input className='form-input' value={`${expense.expense_number} (#${expense.id})`} readOnly /></FormField>
        <FormField id='payment-site' label='Site'><input className='form-input' value={siteName} readOnly /></FormField>
        <FormField id='payment-date' label='Payment Date'><input type='date' className='form-input' value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} /></FormField>
        <FormField id='payment-amount' label='Payment Amount' required><input type='number' min='0.01' step='0.01' className='form-input' value={amount} onChange={(e) => setAmount(e.target.value)} /></FormField>
        <FormField id='payment-method' label='Payment Method'><select className='form-select' value={method} onChange={(e) => setMethod(e.target.value)}><option value='CASH'>Cash</option><option value='BANK_TRANSFER'>Bank Transfer</option><option value='CHEQUE'>Cheque</option><option value='UPI'>UPI</option><option value='OTHER'>Other</option></select></FormField>
        <FormField id='payment-reference' label='Reference Number'><input className='form-input' value={reference} onChange={(e) => setReference(e.target.value)} /></FormField>
        <FormField id='payment-notes' label='Payment Notes'><textarea className='form-input' value={notes} onChange={(e) => setNotes(e.target.value)} /></FormField>
      </form>
    </Modal>
  );
}
