import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, ConfirmDialog, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { deactivateSite, listSitesPage } from '../api/siteApi';
import { useFetch } from '../hooks/useFetch';
import type { SiteOut } from '../types/models';
import { formatDate, formatINR, siteTypeName } from '../types/models';
import { SiteFormModal } from './SiteFormModal';
import './ManagementPage.css';

export function SitesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const fetcher = useCallback(() => listSitesPage({
    page,
    page_size: pageSize,
    search: search || undefined,
    status: status === '' ? undefined : status === 'active',
  }), [page, pageSize, search, status]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search, status]);
  const [createOpen, setCreateOpen] = useState(false);
  const [selected, setSelected] = useState<SiteOut | null>(null);
  const [deactivating, setDeactivating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const navigate = useNavigate();

  async function deactivate() {
    if (!selected) return;
    setDeactivating(true);
    setActionError(null);
    try {
      await deactivateSite(selected.id);
      setSelected(null);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to deactivate site');
    } finally {
      setDeactivating(false);
    }
  }

  const columns: Column<SiteOut>[] = [
    { key: 'code', header: 'Code', render: (r) => r.site_code },
    { key: 'name', header: 'Name', render: (r) => <b>{r.name}</b> },
    { key: 'type', header: 'Type', render: (r) => siteTypeName(r.site_type_id) },
    { key: 'budget', header: 'Budget', render: (r) => formatINR(r.budget) },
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
    {
      key: 'actions',
      header: '',
      render: (r) => r.is_active ? (
        <Button variant='ghost' size='sm' onClick={(event) => { event.stopPropagation(); setSelected(r); }}>Deactivate</Button>
      ) : null,
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Sites'
        subtitle='Manage construction sites'
        actions={
          <Button onClick={() => setCreateOpen(true)}>+ Add Site</Button>
        }
      />
      {(error || actionError) && <ErrorBanner message={error ?? actionError ?? ''} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          search={search}
          searchPlaceholder='Search sites'
          selects={[{ key: 'status', label: 'Site status', value: status, options: [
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
          onRowClick={(r) => navigate('/admin/sites/' + r.id)}
          emptyMessage='No sites yet. Click Add Site to create one.'
        />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
      {createOpen && (
        <SiteFormModal
          mode='create'
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}
      {selected && (
        <ConfirmDialog
          open
          title='Deactivate site?'
          message={`Deactivate ${selected.name}? Active assignments will end and historical records will remain available.`}
          confirmLabel={deactivating ? 'Deactivating...' : 'Deactivate'}
          confirmVariant='danger'
          loading={deactivating}
          onConfirm={() => void deactivate()}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  );
}
