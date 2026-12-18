/**
 * AdminExpensesPage — Admin view of all expenses across the system.
 * Shows all expenses with status filter, links to detail/review.
 */

import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../../components';
import type { Column } from '../../components';
import { listExpensesPage } from '../../api/expenseApi';
import { useFetch } from '../../hooks/useFetch';
import type { AdminExpenseOut } from '../../types/expenses';
import { formatINR, formatDate } from '../../types/models';
import { EXPENSE_STATUS_OPTIONS } from './expenseStatusOptions';
import '../ManagementPage.css';

export function AdminExpensesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [statusFilter, setStatusFilter] = useState('');
  const fetcher = useCallback(() => listExpensesPage<AdminExpenseOut>({
    page,
    page_size: pageSize,
    approval_status: statusFilter || undefined,
  }), [page, pageSize, statusFilter]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, statusFilter]);
  const navigate = useNavigate();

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
      key: 'status',
      header: 'Status',
      render: (r) => (
        <span style={{
          display: 'inline-block', padding: '2px 8px',
          borderRadius: 'var(--radius-full)', fontSize: 'var(--text-xs)',
          fontWeight: 'var(--fw-semibold)', textTransform: 'uppercase',
          background: 'var(--color-draft-bg)', color: 'var(--color-draft)',
        }}>
          {r.approval_status}
        </span>
      ),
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
            Expenses {data ? `(${data.total})` : ''}
          </h3>
          <TableFilters
            selects={[{ key: 'status', label: 'Expense status', value: statusFilter, options: EXPENSE_STATUS_OPTIONS }]}
            onSelectChange={(_, value) => { setStatusFilter(value); setPage(1); }}
            onClear={() => { setStatusFilter(''); setPage(1); }}
          />
        </div>
        <DataTable
          columns={columns}
          rows={data?.items ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          onRowClick={(r) =>
            r.approval_status === 'SUBMITTED'
              ? navigate(`/admin/approvals/${r.id}`)
              : navigate(`/admin/expenses/${r.id}`)
          }
          emptyMessage='No expenses found.'
        />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
