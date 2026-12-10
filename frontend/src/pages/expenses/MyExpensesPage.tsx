/**
 * MyExpensesPage — Operator's list of their own expenses.
 * Supports status filtering and links to expense detail.
 */

import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, StatusBadge, TableFilters } from '../../components';
import type { Column } from '../../components';
import type { ExpenseStatus } from '../../components';
import { listExpensesPage } from '../../api/expenseApi';
import { useFetch } from '../../hooks/useFetch';
import type { OperatorExpenseOut } from '../../types/expenses';
import { formatINR, formatDate } from '../../types/models';
import { EXPENSE_STATUS_OPTIONS } from './expenseStatusOptions';
import '../ManagementPage.css';

export function MyExpensesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [statusFilter, setStatusFilter] = useState('');
  const fetcher = useCallback(() => listExpensesPage<OperatorExpenseOut>({
    page,
    page_size: pageSize,
    approval_status: statusFilter || undefined,
  }), [page, pageSize, statusFilter]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, statusFilter]);
  const navigate = useNavigate();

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
          onRowClick={(r) => navigate(`/operator/my-expenses/${r.id}`)}
          emptyMessage={
            statusFilter
              ? `No ${statusFilter.toLowerCase()} expenses found.`
              : 'No expenses yet. Click New Expense to create one.'
          }
        />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
