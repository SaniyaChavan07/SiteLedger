import { useEffect, useRef, useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createSite, updateSite } from '../api/siteApi';
import { ApiError } from '../api/apiClient';
import type { SiteOut } from '../types/models';
import { useSiteTypes } from '../hooks/useSiteTypes';

interface SiteFormModalProps {
  mode: 'create' | 'edit';
  site?: SiteOut;
  onClose: () => void;
  onSuccess: (saved: SiteOut) => void;
}

// India states and their major cities
const INDIA_STATES: Record<string, string[]> = {
  'Andhra Pradesh': ['Visakhapatnam', 'Vijayawada', 'Guntur', 'Nellore', 'Kurnool', 'Tirupati'],
  'Arunachal Pradesh': ['Itanagar', 'Naharlagun', 'Pasighat'],
  'Assam': ['Guwahati', 'Silchar', 'Dibrugarh', 'Jorhat', 'Nagaon'],
  'Bihar': ['Patna', 'Gaya', 'Bhagalpur', 'Muzaffarpur', 'Purnia'],
  'Chhattisgarh': ['Raipur', 'Bhilai', 'Bilaspur', 'Korba', 'Durg'],
  'Goa': ['Panaji', 'Margao', 'Vasco da Gama', 'Mapusa'],
  'Gujarat': ['Ahmedabad', 'Surat', 'Vadodara', 'Rajkot', 'Bhavnagar', 'Jamnagar', 'Gandhinagar'],
  'Haryana': ['Faridabad', 'Gurgaon', 'Panipat', 'Ambala', 'Hisar', 'Rohtak'],
  'Himachal Pradesh': ['Shimla', 'Manali', 'Dharamshala', 'Solan', 'Mandi'],
  'Jharkhand': ['Ranchi', 'Jamshedpur', 'Dhanbad', 'Bokaro', 'Deoghar'],
  'Karnataka': ['Bengaluru', 'Mysuru', 'Hubballi', 'Mangaluru', 'Belagavi', 'Kalaburagi'],
  'Kerala': ['Thiruvananthapuram', 'Kochi', 'Kozhikode', 'Thrissur', 'Kollam', 'Palakkad'],
  'Madhya Pradesh': ['Bhopal', 'Indore', 'Jabalpur', 'Gwalior', 'Ujjain', 'Sagar'],
  'Maharashtra': ['Mumbai', 'Pune', 'Nagpur', 'Nashik', 'Aurangabad', 'Solapur', 'Kolhapur', 'Thane', 'Navi Mumbai', 'Amravati', 'Satara', 'Sangli'],
  'Manipur': ['Imphal', 'Thoubal', 'Bishnupur'],
  'Meghalaya': ['Shillong', 'Tura', 'Jowai'],
  'Mizoram': ['Aizawl', 'Lunglei', 'Champhai'],
  'Nagaland': ['Kohima', 'Dimapur', 'Mokokchung'],
  'Odisha': ['Bhubaneswar', 'Cuttack', 'Rourkela', 'Berhampur', 'Sambalpur'],
  'Punjab': ['Ludhiana', 'Amritsar', 'Jalandhar', 'Patiala', 'Bathinda'],
  'Rajasthan': ['Jaipur', 'Jodhpur', 'Udaipur', 'Kota', 'Bikaner', 'Ajmer'],
  'Sikkim': ['Gangtok', 'Namchi', 'Gyalshing'],
  'Tamil Nadu': ['Chennai', 'Coimbatore', 'Madurai', 'Tiruchirappalli', 'Salem', 'Tirunelveli'],
  'Telangana': ['Hyderabad', 'Warangal', 'Nizamabad', 'Karimnagar', 'Khammam'],
  'Tripura': ['Agartala', 'Udaipur', 'Dharmanagar'],
  'Uttar Pradesh': ['Lucknow', 'Kanpur', 'Agra', 'Varanasi', 'Meerut', 'Allahabad', 'Ghaziabad', 'Noida'],
  'Uttarakhand': ['Dehradun', 'Haridwar', 'Roorkee', 'Haldwani', 'Rishikesh'],
  'West Bengal': ['Kolkata', 'Howrah', 'Durgapur', 'Asansol', 'Siliguri'],
  'Delhi': ['New Delhi', 'Delhi'],
  'Jammu & Kashmir': ['Srinagar', 'Jammu', 'Anantnag', 'Baramulla'],
  'Ladakh': ['Leh', 'Kargil'],
  'Chandigarh': ['Chandigarh'],
  'Puducherry': ['Puducherry', 'Karaikal', 'Mahe'],
};

const STATE_LIST = Object.keys(INDIA_STATES).sort();

function generateSiteCode(name: string): string {
  const words = name.trim().toUpperCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return '';
  const prefix = words.length === 1
    ? words[0].slice(0, 4)
    : words.map((w) => w[0]).join('').slice(0, 4);
  const suffix = String(Date.now()).slice(-4);
  return `${prefix}-${suffix}`;
}

export function SiteFormModal({ mode, site, onClose, onSuccess }: SiteFormModalProps) {
  const formRef = useRef<HTMLFormElement>(null);
  const [name, setName] = useState(site?.name ?? '');
  const [siteCode, setSiteCode] = useState(site?.site_code ?? '');
  const [siteTypeId, setSiteTypeId] = useState(site?.site_type_id ? String(site.site_type_id) : '');
  const [clientName, setClientName] = useState(site?.client_name ?? '');
  const [state, setState] = useState(site?.state ?? '');
  const [city, setCity] = useState(site?.city ?? '');
  const [address, setAddress] = useState(site?.address ?? '');
  const [pinCode, setPinCode] = useState(site?.pin_code ?? '');
  const [description, setDescription] = useState(site?.description ?? '');
  const [startDate, setStartDate] = useState(site?.start_date ?? '');
  const [expectedCompletionDate, setExpectedCompletionDate] = useState(site?.expected_completion_date ?? '');
  const [budget, setBudget] = useState(site?.budget ?? '0');
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const { data: apiSiteTypes } = useSiteTypes();

  // Auto-generate site code when name changes (create mode only)
  useEffect(() => {
    if (mode === 'create' && name.trim().length >= 2) {
      setSiteCode(generateSiteCode(name));
    }
  }, [name, mode]);

  // Reset city when state changes
  useEffect(() => {
    setCity('');
  }, [state]);

  const cities = state ? (INDIA_STATES[state] ?? []) : [];

  function validate() {
    const e: Record<string, string> = {};
    if (!name.trim()) e.name = 'Name is required';
    if (!siteTypeId) e.site_type_id = 'Site type is required';
    setErrors(e);
    if (Object.keys(e).length > 0) {
      formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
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
          site_type_id: Number(siteTypeId),
          client_name: clientName.trim() || undefined,
          state: state || undefined,
          city: city || undefined,
          address: address.trim() || undefined,
          pin_code: pinCode.trim() || undefined,
          description: description.trim() || undefined,
          start_date: startDate || undefined,
          expected_completion_date: expectedCompletionDate || undefined,
          budget,
        });
      } else {
        result = await updateSite(site!.id, {
          name: name.trim(),
          site_type_id: Number(siteTypeId),
          client_name: clientName.trim() || undefined,
          state: state || undefined,
          city: city || undefined,
          address: address.trim() || undefined,
          pin_code: pinCode.trim() || undefined,
          description: description.trim() || undefined,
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
      formRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
      <form ref={formRef} onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
        {errors.form && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{errors.form}</p>}

        <FormField id='sf-name' label='Site Name' required error={errors.name}>
          <input className='form-input' value={name} onChange={(e) => setName(e.target.value)} placeholder='e.g. Shree Ram Residency' />
        </FormField>

        <FormField id='sf-code' label='Site Code (auto-generated)' error={errors.site_code}>
          <input
            className='form-input'
            value={siteCode}
            onChange={(e) => setSiteCode(e.target.value)}
            readOnly={mode === 'edit'}
            disabled={mode === 'edit'}
            placeholder='Auto-generated from site name'
          />
        </FormField>

        <FormField id='sf-type' label='Site Type' required error={errors.site_type_id}>
          <select className='form-select' value={siteTypeId} onChange={(e) => setSiteTypeId(e.target.value)}>
            <option value=''>Select site type</option>
            {(apiSiteTypes ?? []).map((t) => (
              <option key={t.id} value={String(t.id)}>{t.name}</option>
            ))}
          </select>
        </FormField>

        <FormField id='sf-client' label='Client / Owner Name'>
          <input className='form-input' value={clientName} onChange={(e) => setClientName(e.target.value)} placeholder='Client or owner name' />
        </FormField>

        <FormField id='sf-state' label='State'>
          <select className='form-select' value={state} onChange={(e) => setState(e.target.value)}>
            <option value=''>Select state</option>
            {STATE_LIST.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </FormField>

        <FormField id='sf-city' label='City'>
          <select className='form-select' value={city} onChange={(e) => setCity(e.target.value)} disabled={!state}>
            <option value=''>{state ? 'Select city' : 'Select state first'}</option>
            {cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </FormField>

        <FormField id='sf-addr' label='Address'>
          <input className='form-input' value={address} onChange={(e) => setAddress(e.target.value)} placeholder='Street address' />
        </FormField>

        <FormField id='sf-pin' label='PIN Code'>
          <input className='form-input' value={pinCode} onChange={(e) => setPinCode(e.target.value)} placeholder='6-digit PIN code' maxLength={6} />
        </FormField>

        <FormField id='sf-budget' label='Site Cost Budget (₹)'>
          <input type='number' min='0' step='1' className='form-input' value={budget} onChange={(e) => setBudget(e.target.value)} />
        </FormField>

        <FormField id='sf-start' label='Project Start Date'>
          <input type='date' className='form-input' value={startDate} onChange={(e) => setStartDate(e.target.value)} />
        </FormField>

        <FormField id='sf-completion' label='Expected Completion Date'>
          <input type='date' className='form-input' value={expectedCompletionDate} onChange={(e) => setExpectedCompletionDate(e.target.value)} />
        </FormField>

        <FormField id='sf-description' label='Description'>
          <textarea className='form-input' value={description} onChange={(e) => setDescription(e.target.value)} rows={3} />
        </FormField>
      </form>
    </Modal>
  );
}
