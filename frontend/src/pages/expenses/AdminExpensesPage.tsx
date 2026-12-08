/**
 * AdminExpensesPage — Admin view of all expenses across the system.
 * Shows all expenses with status filter, links to detail/review.
 */

import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, ErrorBanner, PageHeader, StatusBadge } from '../../components';
import type { Column } from '../../components';
import type { ExpenseStatus } from '../../components';
import { useExpenses } from '../../hooks/useExpenses';
import type { OperatorExpenseOut } from '../../types/expenses';
import { formatINR, formatDate } from '../../types/models';
import '../ManagementPage.css';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'DRAFT', label: 'Draft' },
  { value: 'SUBMITTED', label: 'Submitted' },
  { value: 'RETURNED', label: 'Returned' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
];

export function AdminExpensesPage() {
  const { data, loading, error, reload } = useExpenses();
  const [statusFilter, setStatusFilter] = useState('');
  const navigate = useNavigate();

  const filtered = statusFilter
    ? (data ?? []).filter((e) => e.approval_status === statusFilter)
    : (data ?? []);

  const columns: Column<OperatorExpenseOut>[] = [
    {
      key: 'num',
      header: 'Expense #',
      render: (r) => (
        <code style={{ fontSize: 'var(--text-xs)', fontFamily: 'var(--font-mono)' }}>
          {r.expense_number}
        </code>
      ),
    },
    {
      key: 'date',
      header: 'Invoice Date',
      render: (r) => (r.invoice_date ? formatDate(r.invoice_date) : '—'),
    },
    {
      key: 'notes',
      header: 'Description',
      render: (r) => (
        <span style={{ color: 'var(--color-text-secondary)' }}>
          {r.notes ? (r.notes.length > 60 ? r.notes.slice(0, 60) + '…' : r.notes) : '—'}
        </span>
      ),
    },
    {
      key: 'total',
      header: 'Total',
      render: (r) => (
        <strong style={{ color: 'var(--color-primary)' }}>{formatINR(r.total_amount)}</strong>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge status={r.approval_status as ExpenseStatus} />,
    },
    {
      key: 'created',
      header: 'Created',
      render: (r) => formatDate(r.created_at),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Expenses'
        subtitle='All expenses across the system'
      />

      {error && <ErrorBanner message={error} onRetry={reload} />}

      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>
            Expenses {data ? `(${filtered.length})` : ''}
          </h3>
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
          onRowClick={(r) =>
            r.approval_status === 'SUBMITTED'
              ? navigate(`/admin/approvals/${r.id}`)
              : navigate(`/admin/expenses/${r.id}`)
          }
          emptyMessage='No expenses found.'
        />
      </div>
    </div>
  );
}
