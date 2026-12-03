import { useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createSite, updateSite } from '../api/siteApi';
import { ApiError } from '../api/apiClient';
import type { SiteOut } from '../types/models';
import { SITE_TYPES } from '../types/models';
import { useSiteTypes } from '../hooks/useSiteTypes';

interface SiteFormModalProps {
  mode: 'create' | 'edit';
  site?: SiteOut;
  onClose: () => void;
  onSuccess: (saved: SiteOut) => void;
}

export function SiteFormModal({ mode, site, onClose, onSuccess }: SiteFormModalProps) {
  const [name, setName] = useState(site?.name ?? '');
  const [siteCode, setSiteCode] = useState(site?.site_code ?? '');
  const [address, setAddress] = useState(site?.address ?? '');
  const [siteTypeId, setSiteTypeId] = useState(site?.site_type_id ? String(site.site_type_id) : '');
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  // Use API site types when available; fall back to hardcoded list while loading or on error
  const { data: apiSiteTypes } = useSiteTypes();
  const siteTypes = (apiSiteTypes && apiSiteTypes.length > 0) ? apiSiteTypes : SITE_TYPES;

  function validate() {
    const e: Record<string, string> = {};
    if (!name.trim()) e.name = 'Name is required';
    if (mode === 'create' && !siteCode.trim()) e.site_code = 'Site code is required';
    if (!siteTypeId) e.site_type_id = 'Site type is required';
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function handleSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!validate() || submitting) return;
    setSubmitting(true);
    setErrors({});
    try {
      let result: SiteOut;
      if (mode === 'create') {
        result = await createSite({
          name: name.trim(),
          site_code: siteCode.trim(),
          address: address.trim() || undefined,
          site_type_id: Number(siteTypeId),
        });
      } else {
        result = await updateSite(site!.id, {
          name: name.trim(),
          address: address.trim() || undefined,
          site_type_id: Number(siteTypeId),
        });
      }
      onSuccess(result);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setErrors({ site_code: 'Site code already exists' });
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
      title={mode === 'create' ? 'Add Site' : 'Edit Site'}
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
        <FormField id='sf-name' label='Site Name' required error={errors.name}>
          <input className='form-input' value={name} onChange={(e) => setName(e.target.value)} />
        </FormField>
        <FormField id='sf-code' label='Site Code' required={mode === 'create'} error={errors.site_code}>
          <input
            className='form-input'
            value={siteCode}
            onChange={(e) => setSiteCode(e.target.value)}
            readOnly={mode === 'edit'}
            disabled={mode === 'edit'}
          />
        </FormField>
        <FormField id='sf-addr' label='Address' error={errors.address}>
          <input className='form-input' value={address} onChange={(e) => setAddress(e.target.value)} />
        </FormField>
        <FormField id='sf-type' label='Site Type' required error={errors.site_type_id}>
          <select className='form-select' value={siteTypeId} onChange={(e) => setSiteTypeId(e.target.value)}>
            <option value=''>Select site type</option>
            {siteTypes.map((t) => (
              <option key={t.id} value={String(t.id)}>{t.name}</option>
            ))}
          </select>
        </FormField>
      </form>
    </Modal>
  );
}
