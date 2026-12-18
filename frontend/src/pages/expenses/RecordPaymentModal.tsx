import { useRef, useState } from 'react';
import { ApiError } from '../../api/apiClient';
import { downloadPaymentReceipt, recordPayment } from '../../api/expenseApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { AdminExpenseOut } from '../../types/expenses';
import { formatINR } from '../../types/models';

interface Props {
  expense: AdminExpenseOut;
  siteName: string;
  onClose: () => void;
  onSuccess: () => void;
}

export function RecordPaymentModal({ expense, siteName, onClose, onSuccess }: Props) {
  const formRef = useRef<HTMLDivElement>(null);
  const [amount, setAmount] = useState('');
  const [paymentDate, setPaymentDate] = useState(new Date().toISOString().slice(0, 10));
  const [method, setMethod] = useState('BANK_TRANSFER');
  const [notes, setNotes] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [savedPaymentId, setSavedPaymentId] = useState<number | null>(null);

  const outstanding = Number(expense.outstanding);

  function scrollToTop() {
    formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  async function submit(event?: Pick<React.FormEvent, 'preventDefault'>) {
    event?.preventDefault();
    const value = Number(amount);
    if (!amount || value <= 0) {
      setError('Payment amount must be greater than zero');
      scrollToTop();
      return;
    }
    if (value > outstanding) {
      setError(`Payment amount (${formatINR(value)}) cannot exceed outstanding balance (${formatINR(outstanding)})`);
      scrollToTop();
      return;
    }
    setSubmitting(true);
    setError('');
    try {
      const payment = await recordPayment(expense.id, {
        amount,
        payment_method: method,
        payment_date: paymentDate,
        notes: notes || undefined,
      });
      setSavedPaymentId(payment.id);
      onSuccess();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : err instanceof Error ? err.message : 'Failed to record payment');
      scrollToTop();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open onClose={onClose} title='Record Payment' footer={
      <>
        <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
        {savedPaymentId !== null && (
          <Button variant='secondary' onClick={() => void downloadPaymentReceipt(expense.id, savedPaymentId)}>
            Download Receipt
          </Button>
        )}
        <Button variant='primary' onClick={() => void submit()} disabled={submitting || savedPaymentId !== null}>
          {submitting ? <><Spinner size={14} /> Saving...</> : savedPaymentId !== null ? 'Payment Recorded' : 'Record Payment'}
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

          {/* Pending amount display */}
          <div style={{ background: 'var(--color-bg)', border: '1px solid var(--color-border)', borderRadius: 'var(--radius-md)', padding: 'var(--space-4)', display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 'var(--space-3)' }}>
            <div>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Total Amount</div>
              <div style={{ fontWeight: 'var(--fw-bold)', fontSize: 'var(--text-base)' }}>{formatINR(expense.total_amount)}</div>
            </div>
            <div>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Already Paid</div>
              <div style={{ fontWeight: 'var(--fw-bold)', fontSize: 'var(--text-base)', color: 'var(--color-approved)' }}>{formatINR(expense.total_paid)}</div>
            </div>
            <div>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>Pending Amount</div>
              <div style={{ fontWeight: 'var(--fw-bold)', fontSize: 'var(--text-base)', color: 'var(--color-rejected)' }}>{formatINR(outstanding)}</div>
            </div>
          </div>

          <FormField id='payment-expense' label='Expense'>
            <input className='form-input' value={`${expense.expense_number}`} readOnly />
          </FormField>
          <FormField id='payment-site' label='Site'>
            <input className='form-input' value={siteName} readOnly />
          </FormField>
          <FormField id='payment-date' label='Payment Date'>
            <input type='date' className='form-input' value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)} />
          </FormField>
          <FormField id='payment-amount' label={`Payment Amount (max: ${formatINR(outstanding)})`} required>
            <input
              type='number'
              min='1'
              max={outstanding}
              step='1'
              className='form-input'
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder={`Enter amount up to ${formatINR(outstanding)}`}
            />
          </FormField>
          <FormField id='payment-method' label='Payment Method'>
            <select className='form-select' value={method} onChange={(e) => setMethod(e.target.value)}>
              <option value='CASH'>Cash</option>
              <option value='BANK_TRANSFER'>Bank Transfer</option>
              <option value='CHEQUE'>Cheque</option>
              <option value='UPI'>UPI</option>
              <option value='OTHER'>Other</option>
            </select>
          </FormField>
          <FormField id='payment-notes' label='Notes'>
            <textarea className='form-input' value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} placeholder='Optional notes' />
          </FormField>
        </form>
      </div>
    </Modal>
  );
}
