import { useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createSupplier, updateSupplier } from '../api/supplierApi';
import { ApiError } from '../api/apiClient';
import type { SupplierOut } from '../types/models';

interface SupplierFormModalProps {
  mode: 'create' | 'edit';
  supplier?: SupplierOut;
  onClose: () => void;
  onSuccess: (saved: SupplierOut) => void;
}

export function SupplierFormModal({ mode, supplier, onClose, onSuccess }: SupplierFormModalProps) {
  const [name, setName] = useState(supplier?.name ?? '');
  const [contactName, setContactName] = useState(supplier?.contact_name ?? '');
  const [phone, setPhone] = useState(supplier?.phone ?? '');
  const [email, setEmail] = useState(supplier?.email ?? '');
  const [address, setAddress] = useState(supplier?.address ?? '');
  const [gstin, setGstin] = useState(supplier?.gstin ?? '');
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  function validate() {
    const e: Record<string, string> = {};
    if (!name.trim()) e.name = 'Supplier name is required';
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function handleSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!validate() || submitting) return;
    setSubmitting(true);
    setErrors({});
    const payload = {
      name: name.trim(),
      contact_name: contactName.trim() || undefined,
      phone: phone.trim() || undefined,
      email: email.trim() || undefined,
      address: address.trim() || undefined,
      gstin: gstin.trim() || undefined,
    };
    try {
      const result = mode === 'create'
        ? await createSupplier(payload)
        : await updateSupplier(supplier!.id, payload);
      onSuccess(result);
    } catch (err) {
      if (err instanceof ApiError) {
        setErrors({ form: err.message });
      } else {
        setErrors({ form: err instanceof Error ? err.message : 'An error occurred' });
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={mode === 'create' ? 'Add Supplier' : 'Edit Supplier'}
      footer={
        <>
          <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
          <Button variant='primary' onClick={handleSubmit as unknown as React.MouseEventHandler} disabled={submitting}>
            {submitting ? <><Spinner size={14} /> Saving...</> : 'Save'}
          </Button>
        </>
      }
    >
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
        {errors.form && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{errors.form}</p>}
        <FormField id='sup-name' label='Supplier Name' required error={errors.name}>
          <input className='form-input' value={name} onChange={(e) => setName(e.target.value)} />
        </FormField>
        <FormField id='sup-contact' label='Contact Person' error={errors.contact_name}>
          <input className='form-input' value={contactName} onChange={(e) => setContactName(e.target.value)} />
        </FormField>
        <FormField id='sup-phone' label='Phone' error={errors.phone}>
          <input className='form-input' value={phone} onChange={(e) => setPhone(e.target.value)} />
        </FormField>
        <FormField id='sup-email' label='Email' error={errors.email}>
          <input className='form-input' type='email' value={email} onChange={(e) => setEmail(e.target.value)} />
        </FormField>
        <FormField id='sup-addr' label='Address' error={errors.address}>
          <input className='form-input' value={address} onChange={(e) => setAddress(e.target.value)} />
        </FormField>
        <FormField id='sup-gstin' label='GSTIN' error={errors.gstin}>
          <input className='form-input' value={gstin} onChange={(e) => setGstin(e.target.value)} />
        </FormField>
      </form>
    </Modal>
  );
}
