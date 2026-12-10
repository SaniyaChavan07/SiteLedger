import { useCallback, useState } from 'react';
import { DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listActivity } from '../api/activityApi';
import { useFetch } from '../hooks/useFetch';
import type { ActivityEntry } from '../types/activity';
import { formatDate } from '../types/models';
import './ManagementPage.css';

export function ActivityPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [action, setAction] = useState('');
  const [entityType, setEntityType] = useState('');
  const fetcher = useCallback(() => listActivity({
    page,
    page_size: pageSize,
    action: action || undefined,
    entity_type: entityType || undefined,
  }), [action, entityType, page, pageSize]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, action, entityType]);

  const columns: Column<ActivityEntry>[] = [
    { key: 'time', header: 'Time', render: (row) => formatDate(row.created_at) },
    { key: 'action', header: 'Action', render: (row) => <strong>{row.action.replaceAll('_', ' ')}</strong> },
    { key: 'entity', header: 'Entity', render: (row) => `${row.entity_type} #${row.entity_id}` },
    { key: 'description', header: 'Description', render: (row) => row.description },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Activity' subtitle='Real business actions recorded by SiteLedger' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          selects={[
            { key: 'action', label: 'Action', value: action, options: [
              { value: '', label: 'All actions' },
              { value: 'SITE_CREATED', label: 'Site created' },
              { value: 'SITE_DEACTIVATED', label: 'Site deactivated' },
              { value: 'EXPENSE_SUBMITTED', label: 'Expense submitted' },
              { value: 'EXPENSE_APPROVED', label: 'Expense approved' },
              { value: 'PAYMENT_RECORDED', label: 'Payment recorded' },
            ] },
            { key: 'entity', label: 'Entity', value: entityType, options: [
              { value: '', label: 'All entities' },
              { value: 'site', label: 'Site' },
              { value: 'expense', label: 'Expense' },
              { value: 'payment', label: 'Payment' },
              { value: 'user', label: 'User' },
            ] },
          ]}
          onSelectChange={(key, value) => {
            setPage(1);
            if (key === 'action') setAction(value);
            else setEntityType(value);
          }}
          onClear={() => { setAction(''); setEntityType(''); setPage(1); }}
        />
        <DataTable columns={columns} rows={data?.items ?? []} loading={loading} rowKey={(row) => row.id} emptyMessage='No activity found.' />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
