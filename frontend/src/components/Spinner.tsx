import './Spinner.css';

interface SpinnerProps {
  size?: number;
  label?: string;
}

export function Spinner({ size = 24, label = 'Loading...' }: SpinnerProps) {
  const r = (size - 4) / 2;
  const cx = size / 2;
  return (
    <svg
      width={size}
      height={size}
      viewBox={'0 0 ' + size + ' ' + size}
      fill='none'
      role='status'
      aria-label={label}
      className='spinner'
    >
      <circle cx={cx} cy={cx} r={r} stroke='var(--color-border)' strokeWidth='3' />
      <path
        d={'M' + cx + ' ' + (cx - r) + ' a' + r + ' ' + r + ' 0 0 1 ' + r + ' ' + r}
        stroke='var(--color-primary)'
        strokeWidth='3'
        strokeLinecap='round'
      />
    </svg>
  );
}
