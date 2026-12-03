import type { ReactNode } from 'react';
import './EmptyState.css';

interface EmptyStateProps {
  message: string;
  hint?: string;
  action?: ReactNode;
}

export function EmptyState({ message, hint, action }: EmptyStateProps) {
  return (
    <div className='empty-state'>
      <p className='empty-state__message'>{message}</p>
      {hint && <p className='empty-state__hint'>{hint}</p>}
      {action && <div className='empty-state__action'>{action}</div>}
    </div>
  );
}
