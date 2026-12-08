/**
 * MyExpensesPage — Operator's list of their own expenses.
 * Supports status filtering and links to expense detail.
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader, StatusBadge } from '../../components';
import type { Column } from '../../components';
import type { ExpenseStatus } from '../../components';
import { useExpenses } from '../../hooks/useExpenses';
import type { OperatorExpenseOut } from '../../types/expenses';
import { formatINR, formatDate } from '../../types/models';
import '../ManagementPage.css';

const STATUS_OPTIONS: Array<{ value: string; label: string }> = [
  { value: '', label: 'All Statuses' },
  { value: 'DRAFT', label: 'Draft' },
  { value: 'SUBMITTED', label: 'Submitted' },
  { value: 'RETURNED', label: 'Returned' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
];

export function MyExpensesPage() {
  const { data, loading, error, reload } = useExpenses();
  const [statusFilter, setStatusFilter] = useState('');
  const navigate = useNavigate();

  const filtered =
    statusFilter
      ? (data ?? []).filter((e) => e.approval_status === statusFilter)
      : (data ?? []);

  const columns: Column<OperatorExpenseOut>[] = [
    { key: 'num', header: 'Expense #', render: (r) => <code style={{ fontSize: 'var(--text-xs)', fontFamily: 'var(--font-mono)' }}>{r.expense_number}</code> },
    {
      key: 'date',
      header: 'Invoice Date',
      render: (r) => r.invoice_date ? formatDate(r.invoice_date) : '-',
    },
    { key: 'notes', header: 'Description', render: (r) => r.notes ?? '-' },
    { key: 'total', header: 'Total', render: (r) => formatINR(r.total_amount) },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge status={r.approval_status as ExpenseStatus} />,
    },
    { key: 'created', header: 'Created', render: (r) => formatDate(r.created_at) },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='My Expenses'
        subtitle='Track your expense submissions'
        actions={
          <Button onClick={() => navigate('/operator/my-expenses/new')}>
            + New Expense
          </Button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={reload} />}

      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>Expenses</h3>
          <select
            className='form-select'
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            style={{ width: 'auto', minWidth: 160 }}
            aria-label='Filter by status'
          >
            {STATUS_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>
        <DataTable
          columns={columns}
          rows={filtered}
          loading={loading}
          rowKey={(r) => r.id}
          onRowClick={(r) => navigate(`/operator/my-expenses/${r.id}`)}
          emptyMessage={
            statusFilter
              ? `No ${statusFilter.toLowerCase()} expenses found.`
              : 'No expenses yet. Click New Expense to create one.'
          }
        />
      </div>
    </div>
  );
}
