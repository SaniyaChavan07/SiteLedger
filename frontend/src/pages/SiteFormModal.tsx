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
  const [description, setDescription] = useState(site?.description ?? '');
  const [city, setCity] = useState(site?.city ?? '');
  const [state, setState] = useState(site?.state ?? '');
  const [pinCode, setPinCode] = useState(site?.pin_code ?? '');
  const [clientName, setClientName] = useState(site?.client_name ?? '');
  const [startDate, setStartDate] = useState(site?.start_date ?? '');
  const [expectedCompletionDate, setExpectedCompletionDate] = useState(site?.expected_completion_date ?? '');
  const [budget, setBudget] = useState(site?.budget ?? '0');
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
          description: description.trim() || undefined,
          city: city.trim() || undefined,
          state: state.trim() || undefined,
          pin_code: pinCode.trim() || undefined,
          client_name: clientName.trim() || undefined,
          start_date: startDate || undefined,
          expected_completion_date: expectedCompletionDate || undefined,
          budget,
        });
      } else {
        result = await updateSite(site!.id, {
          name: name.trim(),
          address: address.trim() || undefined,
          site_type_id: Number(siteTypeId),
          description: description.trim() || undefined,
          city: city.trim() || undefined,
          state: state.trim() || undefined,
          pin_code: pinCode.trim() || undefined,
          client_name: clientName.trim() || undefined,
          start_date: startDate || undefined,
          expected_completion_date: expectedCompletionDate || undefined,
          budget,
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
        <FormField id='sf-description' label='Description'>
          <textarea className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} />
        </FormField>
        <FormField id='sf-city' label='City'>
          <input className='form-input' value={city} onChange={(e) => setCity(e.target.value)} />
        </FormField>
        <FormField id='sf-state' label='State'>
          <input className='form-input' value={state} onChange={(e) => setState(e.target.value)} />
        </FormField>
        <FormField id='sf-pin' label='PIN Code'>
          <input className='form-input' value={pinCode} onChange={(e) => setPinCode(e.target.value)} />
        </FormField>
        <FormField id='sf-client' label='Client / Owner Name'>
          <input className='form-input' value={clientName} onChange={(e) => setClientName(e.target.value)} />
        </FormField>
        <FormField id='sf-start' label='Project Start Date'>
          <input type='date' className='form-input' value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </FormField>
        <FormField id='sf-completion' label='Expected Completion Date'>
          <input type='date' className='form-input' value={expectedCompletionDate} onChange={(e) => setExpectedCompletionDate(e.target.value)} />
        </FormField>
        <FormField id='sf-budget' label='Site Cost Budget'>
          <input type='number' min='0' step='0.01' className='form-input' value={budget} onChange={(e) => setBudget(e.target.value)} />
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
