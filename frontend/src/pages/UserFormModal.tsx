import { useState } from 'react';
import { Button, FormField, Modal, Spinner } from '../components';
import { createUser } from '../api/userApi';
import { ApiError } from '../api/apiClient';
import type { UserOut } from '../types/models';

interface UserFormModalProps {
  onClose: () => void;
  onSuccess: (user: UserOut) => void;
}

export function UserFormModal({ onClose, onSuccess }: UserFormModalProps) {
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState('SITE_OPERATOR');
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<Record<string, string>>({});

  function validate() {
    const e: Record<string, string> = {};
    if (!fullName.trim()) e.full_name = 'Full name is required';
    if (!email.trim()) e.email = 'Email is required';
    if (!password) e.password = 'Password is required';
    else if (password.length < 8) e.password = 'Password must be at least 8 characters';
    if (!role) e.role = 'Role is required';
    setErrors(e);
    return Object.keys(e).length === 0;
  }

  async function handleSubmit(ev: React.FormEvent) {
    ev.preventDefault();
    if (!validate() || submitting) return;
    setSubmitting(true);
    setErrors({});
    try {
      const result = await createUser({
        full_name: fullName.trim(),
        email: email.trim().toLowerCase(),
        password,
        role,
      });
      onSuccess(result);
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setErrors({ email: 'Email already registered' });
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
      title='Add User'
      footer={
        <>
          <Button variant='ghost' onClick={onClose} disabled={submitting}>Cancel</Button>
          <Button variant='primary' onClick={handleSubmit as unknown as React.MouseEventHandler} disabled={submitting}>
            {submitting ? <><Spinner size={14} /> Saving...</> : 'Create User'}
          </Button>
        </>
      }
    >
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 'var(--space-5)' }}>
        {errors.form && <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)' }}>{errors.form}</p>}
        <FormField id='uf-name' label='Full Name' required error={errors.full_name}>
          <input className='form-input' value={fullName} onChange={(e) => setFullName(e.target.value)} />
        </FormField>
        <FormField id='uf-email' label='Email' required error={errors.email}>
          <input className='form-input' type='email' value={email} onChange={(e) => setEmail(e.target.value)} />
        </FormField>
        <FormField id='uf-pass' label='Password' required error={errors.password}>
          <input className='form-input' type='password' value={password} onChange={(e) => setPassword(e.target.value)} />
        </FormField>
        <FormField id='uf-role' label='Role' required error={errors.role}>
          <select className='form-select' value={role} onChange={(e) => setRole(e.target.value)}>
            <option value='SITE_OPERATOR'>Site Operator</option>
            <option value='ADMIN'>Admin</option>
          </select>
        </FormField>
      </form>
    </Modal>
  );
}
