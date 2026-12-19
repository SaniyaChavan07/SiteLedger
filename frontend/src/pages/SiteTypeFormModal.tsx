import { useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createSiteType } from '../api/siteTypeApi';

interface Props {
  onClose: () => void;
  onSuccess: () => void;
}

export function SiteTypeFormModal({ onClose, onSuccess }: Props) {
  const [name, setName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  async function handleSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!name.trim()) { setError('Site type name is required'); return; }
    setSubmitting(true);
    setError('');
    try {
      await createSiteType({ name: name.trim() });
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create site type');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      title='Add Site Type'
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
        {error && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{error}</p>}
        <FormField id='st-name' label='Site Type Name' required>
          <input
            className='form-input'
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder='e.g. Residential Building, Commercial Complex'
            autoFocus
          />
        </FormField>
      </form>
    </Modal>
  );
}
