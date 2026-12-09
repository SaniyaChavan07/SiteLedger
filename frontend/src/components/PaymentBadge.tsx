import './PaymentBadge.css';

export type PaymentStatus = 'NOT_PAID' | 'PARTIALLY_PAID' | 'PAID';

interface PaymentBadgeProps {
  status: PaymentStatus | string;
}

const PAYMENT_LABEL: Record<PaymentStatus, string> = {
  NOT_PAID: 'Not Paid',
  PARTIALLY_PAID: 'Partial',
  PAID: 'Paid',
};

export function PaymentBadge({ status }: PaymentBadgeProps) {
  const key = status as PaymentStatus;
  const label = PAYMENT_LABEL[key] ?? status;
  return (
    <span
      className={[
        'payment-badge',
        `payment-badge--${status.toLowerCase().replace('_', '-')}`,
      ].join(' ')}
    >
      {label}
    </span>
  );
}
