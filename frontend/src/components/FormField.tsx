import type { ReactElement } from 'react';
import { cloneElement } from 'react';
import './FormField.css';

interface FormFieldProps {
  id: string;
  label: string;
  error?: string;
  required?: boolean;
  children: ReactElement<Record<string, unknown>>;
}

export function FormField({ id, label, error, required, children }: FormFieldProps) {
  const errorId = id + '-error';
  const child = cloneElement(children, {
    id,
    'aria-invalid': !!error,
    'aria-describedby': error ? errorId : undefined,
  });
  return (
    <div className='form-field'>
      <label htmlFor={id} className={'form-field__label' + (required ? ' form-field__label--required' : '')}>
        {label}
      </label>
      <div className='form-field__control'>{child}</div>
      {error && (
        <p id={errorId} className='form-field__error' role='alert'>
          {error}
        </p>
      )}
    </div>
  );
}
