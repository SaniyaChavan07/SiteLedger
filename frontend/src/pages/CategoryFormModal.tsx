import { useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createCategory, updateCategory } from '../api/categoryApi';
import { ApiError } from '../api/apiClient';
import type { CategoryOut } from '../types/models';
import { useSiteTypes } from '../hooks/useSiteTypes';

interface CategoryFormModalProps {
  mode?: 'create' | 'edit';
  category?: CategoryOut;
  onClose: () => void;
  onSuccess: (category: CategoryOut) => void;
}

export function CategoryFormModal({ mode = 'create', category, onClose, onSuccess }: CategoryFormModalProps) {
  const [name, setName] = useState(category?.name ?? '');
  const [description, setDescription] = useState(category?.description ?? '');
  const [siteTypeId, setSiteTypeId] = useState(
    category?.site_type_id != null ? String(category.site_type_id) : ''
  );
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const { data: siteTypes, loading: typesLoading } = useSiteTypes();

  function validate() {
    const e: Record<string, string> = {};
    if (!name.trim()) e.name = 'Category name is required';
    else if (name.trim().length < 2) e.name = 'Category name must be at least 2 characters';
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
      description: description.trim() || undefined,
      site_type_id: siteTypeId ? Number(siteTypeId) : undefined,
    };
    try {
      const result = mode === 'edit' && category
        ? await updateCategory(category.id, payload)
        : await createCategory(payload);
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
      title={mode === 'edit' ? 'Edit Category' : 'Add Category'}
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
        <FormField id='cat-name' label='Category Name' required error={errors.name}>
          <input className='form-input' value={name} onChange={(e) => setName(e.target.value)} />
        </FormField>
        <FormField id='cat-desc' label='Description' error={errors.description}>
          <input className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} />
        </FormField>
        <FormField id='cat-type' label='Site Type (optional)' error={errors.site_type_id}>
          <select className='form-select' value={siteTypeId} onChange={(e) => setSiteTypeId(e.target.value)} disabled={typesLoading}>
            <option value=''>All Types</option>
            {(siteTypes ?? []).map((t) => (
              <option key={t.id} value={String(t.id)}>{t.name}</option>
            ))}
          </select>
        </FormField>
      </form>
    </Modal>
  );
}
