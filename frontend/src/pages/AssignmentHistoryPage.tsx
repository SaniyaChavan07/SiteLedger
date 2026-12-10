import { useCallback, useState } from 'react';
import { DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listAllAssignments } from '../api/userApi';
import { useFetch } from '../hooks/useFetch';
import type { AssignmentOut } from '../types/models';
import { formatDate } from '../types/models';
import './ManagementPage.css';

export function AssignmentHistoryPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [status, setStatus] = useState('');
  const fetcher = useCallback(() => listAllAssignments({
    page,
    page_size: pageSize,
    is_active: status === '' ? undefined : status === 'active',
  }), [page, pageSize, status]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, status]);

  const columns: Column<AssignmentOut>[] = [
    { key: 'site', header: 'Site', render: (row) => row.site_name ?? `Site #${row.site_id}` },
    { key: 'operator', header: 'Operator', render: (row) => row.operator_name ?? `User #${row.operator_id}` },
    { key: 'assigned', header: 'Assigned', render: (row) => formatDate(row.assigned_at) },
    { key: 'ended', header: 'Ended', render: (row) => row.ended_at ? formatDate(row.ended_at) : '—' },
    { key: 'status', header: 'Status', render: (row) => <span className={'badge ' + (row.is_active ? 'badge--active' : 'badge--inactive')}>{row.is_active ? 'Active' : 'Ended'}</span> },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Assignment History' subtitle='Current and historical operator assignments' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          selects={[{ key: 'status', label: 'Assignment status', value: status, options: [
            { value: '', label: 'All assignments' },
            { value: 'active', label: 'Active' },
            { value: 'ended', label: 'Ended' },
          ] }]}
          onSelectChange={(_, value) => { setStatus(value); setPage(1); }}
          onClear={() => { setStatus(''); setPage(1); }}
        />
        <DataTable columns={columns} rows={data?.items ?? []} loading={loading} rowKey={(row) => row.id} emptyMessage='No assignments found.' />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
