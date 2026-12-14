import { useState } from 'react';
import { ApiError } from '../api/apiClient';
import { useAuth } from '../auth';
import './LoginPage.css';

/** Login page -- wired to POST /api/v1/auth/login.
 *  On success the AuthContext fetches /me, verifies the role,
 *  and navigates to the correct dashboard. */
export function LoginPage() {
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<{ email?: string; password?: string; form?: string }>({});

  function validate(): boolean {
    const next: typeof errors = {};
    if (!email.trim()) next.email = 'Email address is required';
    else if (!/^[^@]+@[^@]+\.[^@]+$/.test(email.trim())) next.email = 'Enter a valid email address';
    if (!password) next.password = 'Password is required';
    setErrors(next);
    return Object.keys(next).length === 0;
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!validate()) return;
    if (submitting) return;

    setSubmitting(true);
    setErrors({});

    try {
      await login(email.trim().toLowerCase(), password);
      // navigation happens inside AuthContext.login()
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setErrors({ form: err.message });
        } else if (err.status === 0 || err.message.includes('fetch')) {
          setErrors({ form: 'Cannot reach the server. Check your connection.' });
        } else {
          setErrors({ form: err.message || 'An unexpected error occurred.' });
        }
      } else if (err instanceof Error) {
        if (err.message === 'Account is disabled') {
          setErrors({ form: 'Your account has been disabled. Contact your administrator.' });
        } else if (err.message === 'Failed to fetch') {
          setErrors({ form: 'Cannot reach the server. Check your connection.' });
        } else {
          setErrors({ form: err.message });
        }
      } else {
        setErrors({ form: 'An unexpected error occurred.' });
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className='login-bg'>
      <div className='login-card'>
        <div className='login-card__logo'>
          <span className='login-card__logo-icon'>SJGE</span>
          <span className='login-card__logo-text'>Shree Jay Ganesh Enterprises</span>
        </div>
        <h1 className='login-card__title'>Sign in to your account</h1>
        <p className='login-card__subtitle'>Construction site expense management</p>

        {errors.form && (
          <div className='login-form__alert' role='alert'>
            {errors.form}
          </div>
        )}

        <form className='login-form' onSubmit={handleSubmit} noValidate>
          <div className='login-form__field'>
            <label htmlFor='email' className='login-form__label'>
              Email address
            </label>
            <input
              id='email'
              type='email'
              className={['login-form__input', errors.email ? 'login-form__input--error' : ''].filter(Boolean).join(' ')}
              placeholder='Enter your mail'
              autoComplete='email'
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={submitting}
            />
            {errors.email && (
              <p className='login-form__field-error' role='alert'>{errors.email}</p>
            )}
          </div>

          <div className='login-form__field'>
            <label htmlFor='password' className='login-form__label'>
              Password
            </label>
            <div className='login-form__password-wrap'>
              <input
                id='password'
                type={showPassword ? 'text' : 'password'}
                className={['login-form__input', errors.password ? 'login-form__input--error' : ''].filter(Boolean).join(' ')}
                placeholder='Enter your password'
                autoComplete='current-password'
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                disabled={submitting}
              />
              <button
                type='button'
                className='login-form__show-pw'
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword((v) => !v)}
                tabIndex={-1}
              >
                {showPassword ? <EyeOffIcon /> : <EyeIcon />}
              </button>
            </div>
            {errors.password && (
              <p className='login-form__field-error' role='alert'>{errors.password}</p>
            )}
          </div>

          <button
            type='submit'
            className='login-form__btn'
            disabled={submitting}
          >
            {submitting ? (
              <span className='login-form__btn-loading'>
                <SpinnerSmall /> Signing in...
              </span>
            ) : (
              'Sign in'
            )}
          </button>
        </form>
      </div>
    </div>
  );
}

function EyeIcon() {
  return (
    <svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' strokeWidth='2' strokeLinecap='round' strokeLinejoin='round' aria-hidden='true'>
      <path d='M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z' />
      <circle cx='12' cy='12' r='3' />
    </svg>
  );
}

function EyeOffIcon() {
  return (
    <svg width='16' height='16' viewBox='0 0 24 24' fill='none' stroke='currentColor' strokeWidth='2' strokeLinecap='round' strokeLinejoin='round' aria-hidden='true'>
      <path d='M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94' />
      <path d='M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19' />
      <line x1='1' y1='1' x2='23' y2='23' />
    </svg>
  );
}

function SpinnerSmall() {
  return (
    <svg width='14' height='14' viewBox='0 0 14 14' fill='none' style={{ animation: 'sl-spin 0.8s linear infinite', display: 'inline-block', verticalAlign: 'middle' }}>
      <circle cx='7' cy='7' r='5.5' stroke='rgba(255,255,255,0.3)' strokeWidth='2' />
      <path d='M7 1.5a5.5 5.5 0 0 1 5.5 5.5' stroke='white' strokeWidth='2' strokeLinecap='round' />
    </svg>
  );
}
