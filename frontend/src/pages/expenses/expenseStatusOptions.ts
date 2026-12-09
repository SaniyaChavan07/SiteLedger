import type { ExpenseStatus } from '../../components';

export const EXPENSE_STATUS_OPTIONS: ReadonlyArray<{
  value: ExpenseStatus | '';
  label: string;
}> = [
  { value: '', label: 'All Statuses' },
  { value: 'DRAFT', label: 'Draft' },
  { value: 'SUBMITTED', label: 'Submitted' },
  { value: 'RETURNED', label: 'Returned' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
];
