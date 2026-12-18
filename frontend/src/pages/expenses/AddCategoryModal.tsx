import { useState } from 'react';
import { ApiError } from '../../api/apiClient';
import { createCategory } from '../../api/categoryApi';
import { Button, FormField, Modal, Spinner } from '../../components';
import type { CategoryOut } from '../../types/models';

interface Props {
  onClose: () => void;
  onCreated: (category: CategoryOut) => void;
}

export function AddCategoryModal({ onClose, onCreated }: Props) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) { setError('Category name is required'); return; }
    setSubmitting(true);
    setError('');
    try {
      const category = await createCategory({
        name: name.trim(),
        description: description.trim() || undefined,
      });
      onCreated(category);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 409
          ? 'A category with this name already exists'
          : err instanceof Error ? err.message : 'Failed to create category'
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal open onClose={onClose} title='Add New Category' footer={
      <>
        <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
        <Button variant='primary' onClick={submit as unknown as React.MouseEventHandler} disabled={submitting}>
          {submitting ? <><Spinner size={14} /> Saving...</> : 'Save Category'}
        </Button>
      </>
    }>
      <form onSubmit={submit} style={{ display: 'grid', gap: 'var(--space-4)' }}>
        {error && <p style={{ color: 'var(--color-rejected)' }}>{error}</p>}
        <FormField id='cat-name' label='Category Name' required>
          <input className='form-input' value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </FormField>
        <FormField id='cat-desc' label='Description'>
          <input className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} />
        </FormField>
      </form>
    </Modal>
  );
}
