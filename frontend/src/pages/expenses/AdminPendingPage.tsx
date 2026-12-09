/**
 * AdminPendingPage — The admin queue of SUBMITTED expenses awaiting decision.
 * Shows a table of pending expenses with key metadata.
 * Clicking a row navigates to the AdminExpenseReviewPage.
 */

import { useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, ErrorBanner, PageHeader } from '../../components';
import type { Column } from '../../components';
import { listPendingExpenses } from '../../api/expenseApi';
import type { AdminExpenseOut } from '../../types/expenses';
import { useFetch } from '../../hooks/useFetch';
import { formatINR, formatDate } from '../../types/models';
import '../ManagementPage.css';

export function AdminPendingPage() {
  const navigate = useNavigate();
  const fetcher = useCallback(() => listPendingExpenses(), []);
  const { data, loading, error, reload } = useFetch<AdminExpenseOut[]>(fetcher);

  const columns: Column<AdminExpenseOut>[] = [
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
      key: 'submitted',
      header: 'Submitted',
      render: (r) => (r.submitted_at ? formatDate(r.submitted_at) : '—'),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Pending Approvals'
        subtitle='Expenses awaiting your decision'
        actions={
          <button
            onClick={reload}
            style={{
              background: 'none',
              border: '1px solid var(--color-border)',
              borderRadius: 'var(--radius-sm)',
              padding: '6px 12px',
              cursor: 'pointer',
              fontSize: 'var(--text-sm)',
              color: 'var(--color-text-secondary)',
            }}
            aria-label='Refresh pending expenses'
          >
            ↻ Refresh
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={reload} />}

      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>
            Submitted Expenses {data ? `(${data.length})` : ''}
          </h3>
        </div>
        <DataTable
          columns={columns}
          rows={data ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          onRowClick={(r) => navigate(`/admin/approvals/${r.id}`)}
          emptyMessage='No expenses pending approval.'
        />
      </div>
    </div>
  );
}
