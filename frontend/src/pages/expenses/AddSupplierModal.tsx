import { useState } from 'react';
import { ApiError } from '../../api/apiClient';
import { createSupplier } from '../../api/supplierApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { SupplierOut } from '../../types/models';

interface Props {
  onClose: () => void;
  onCreated: (supplier: SupplierOut) => void;
}

export function AddSupplierModal({ onClose, onCreated }: Props) {
  const [name, setName] = useState('');
  const [contactName, setContactName] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [address, setAddress] = useState('');
  const [gstin, setGstin] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) { setError('Supplier name is required'); return; }
    setSubmitting(true);
    setError('');
    try {
      const supplier = await createSupplier({
        name: name.trim(), contact_name: contactName.trim() || undefined,
        phone: phone.trim() || undefined, email: email.trim() || undefined,
        address: address.trim() || undefined, gstin: gstin.trim() || undefined,
      });
      onCreated(supplier);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409
        ? 'A supplier with this name already exists'
        : err instanceof Error ? err.message : 'Failed to create supplier');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open onClose={onClose} title='Add New Supplier' footer={
      <>
        <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
        <Button variant='primary' onClick={submit as unknown as React.MouseEventHandler} disabled={submitting}>
          {submitting ? <><Spinner size={14} /> Saving...</> : 'Save Supplier'}
        </Button>
      </>
    }>
      <form onSubmit={submit} style={{ display: 'grid', gap: 'var(--space-4)' }}>
        {error && <p style={{ color: 'var(--color-rejected)' }}>{error}</p>}
        <FormField id='supplier-name' label='Supplier Name' required><input className='form-input' value={name} onChange={(e) => setName(e.target.value)} /></FormField>
        <FormField id='supplier-contact' label='Contact Person'><input className='form-input' value={contactName} onChange={(e) => setContactName(e.target.value)} /></FormField>
        <FormField id='supplier-phone' label='Mobile Number'><input className='form-input' value={phone} onChange={(e) => setPhone(e.target.value)} /></FormField>
        <FormField id='supplier-email' label='Email'><input type='email' className='form-input' value={email} onChange={(e) => setEmail(e.target.value)} /></FormField>
        <FormField id='supplier-address' label='Address'><textarea className='form-input' value={address} onChange={(e) => setAddress(e.target.value)} /></FormField>
        <FormField id='supplier-gstin' label='GSTIN'><input className='form-input' value={gstin} onChange={(e) => setGstin(e.target.value)} /></FormField>
      </form>
    </Modal>
  );
}
