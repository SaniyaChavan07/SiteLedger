import { useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { useCategories } from '../hooks/useCategories';
import type { CategoryOut } from '../types/models';
import { formatDate, siteTypeName } from '../types/models';
import { CategoryFormModal } from './CategoryFormModal';
import './ManagementPage.css';

export function CategoriesPage() {
  const { data, loading, error, reload } = useCategories();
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
        <DataTable
          columns={columns}
          rows={data ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No categories yet.'
        />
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
