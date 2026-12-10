import { useCallback, useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listCategoriesPage } from '../api/categoryApi';
import { useFetch } from '../hooks/useFetch';
import type { CategoryOut } from '../types/models';
import { formatDate, siteTypeName } from '../types/models';
import { CategoryFormModal } from './CategoryFormModal';
import './ManagementPage.css';

export function CategoriesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const fetcher = useCallback(() => listCategoriesPage({
    page,
    page_size: pageSize,
    search: search || undefined,
    status: status === '' ? undefined : status === 'active',
  }), [page, pageSize, search, status]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search, status]);
  const [createOpen, setCreateOpen] = useState(false);

  const columns: Column<CategoryOut>[] = [
    { key: 'name',  header: 'Name',      render: (r) => r.name },
    { key: 'desc',  header: 'Description', render: (r) => r.description ?? '-' },
    {
      key: 'type',
      header: 'Site Type',
      render: (r) => r.site_type_id == null ? 'All types' : siteTypeName(r.site_type_id),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <span className={'badge ' + (r.is_active ? 'badge--active' : 'badge--inactive')}>
          {r.is_active ? 'Active' : 'Inactive'}
        </span>
      ),
    },
    { key: 'created', header: 'Created', render: (r) => formatDate(r.created_at) },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Expense Categories'
        subtitle='Manage expense categories'
        actions={<Button onClick={() => setCreateOpen(true)}>+ Add Category</Button>}
      />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          search={search}
          searchPlaceholder='Search categories'
          selects={[{ key: 'status', label: 'Category status', value: status, options: [
            { value: '', label: 'All statuses' },
            { value: 'active', label: 'Active' },
            { value: 'inactive', label: 'Inactive' },
          ] }]}
          onSearchChange={(value) => { setSearch(value); setPage(1); }}
          onSelectChange={(_, value) => { setStatus(value); setPage(1); }}
          onClear={() => { setSearch(''); setStatus(''); setPage(1); }}
        />
        <DataTable
          columns={columns}
          rows={data?.items ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No categories yet.'
        />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
      {createOpen && (
        <CategoryFormModal
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}
    </div>
  );
}
