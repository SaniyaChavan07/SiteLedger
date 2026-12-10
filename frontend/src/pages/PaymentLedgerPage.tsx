import { useCallback, useState } from 'react';
import { DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listAllPayments } from '../api/paymentApi';
import { useFetch } from '../hooks/useFetch';
import type { PaymentOut } from '../types/expenses';
import { formatDate } from '../types/models';
import { formatCurrency } from '../utils/currency';
import './ManagementPage.css';

const PAYMENT_MODES = [
  { value: '', label: 'All methods' },
  { value: 'CASH', label: 'Cash' },
  { value: 'BANK_TRANSFER', label: 'Bank transfer' },
  { value: 'CHEQUE', label: 'Cheque' },
  { value: 'UPI', label: 'UPI' },
  { value: 'OTHER', label: 'Other' },
];

export function PaymentLedgerPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [mode, setMode] = useState('');
  const fetcher = useCallback(() => listAllPayments({
    page,
    page_size: pageSize,
    payment_mode: mode || undefined,
  }), [mode, page, pageSize]);
  const { data, loading, error, reload } = useFetch(fetcher, [mode, page, pageSize]);

  const columns: Column<PaymentOut>[] = [
    { key: 'expense', header: 'Expense', render: (row) => `Expense #${row.expense_id}` },
    { key: 'date', header: 'Date', render: (row) => formatDate(row.payment_date) },
    { key: 'amount', header: 'Amount', render: (row) => <strong>{formatCurrency(row.amount)}</strong> },
    { key: 'method', header: 'Method', render: (row) => row.payment_mode.replaceAll('_', ' ') },
    { key: 'reference', header: 'Reference', render: (row) => row.reference_number ?? '—' },
    { key: 'remarks', header: 'Remarks', render: (row) => row.remarks ?? '—' },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Payment Ledger' subtitle='Paginated payment history across approved expenses' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          selects={[{ key: 'mode', label: 'Payment method', value: mode, options: PAYMENT_MODES }]}
          onSelectChange={(_, value) => { setMode(value); setPage(1); }}
          onClear={() => { setMode(''); setPage(1); }}
        />
        <DataTable columns={columns} rows={data?.items ?? []} loading={loading} rowKey={(row) => row.id} emptyMessage='No payments found.' />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
