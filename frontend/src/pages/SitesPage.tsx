import { useCallback, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { activateSite, deactivateSite, deleteSite, listSitesPage } from '../api/siteApi';
import { useFetch } from '../hooks/useFetch';
import { useSiteTypes } from '../hooks/useSiteTypes';
import type { SiteOut } from '../types/models';
import { formatDate, formatINR } from '../types/models';
import { SiteFormModal } from './SiteFormModal';
import './ManagementPage.css';
import './SitesPage.css';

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
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const navigate = useNavigate();

  // Deactivate/Activate confirm
  const [toggleTarget, setToggleTarget] = useState<SiteOut | null>(null);

  // Delete confirm
  const [deleteTarget, setDeleteTarget] = useState<SiteOut | null>(null);
  const [deleteInput, setDeleteInput] = useState('');
  const deleteInputRef = useRef<HTMLInputElement>(null);

  async function handleToggle() {
    if (!toggleTarget) return;
    setActionLoading(true);
    setActionError(null);
    try {
      if (toggleTarget.is_active) {
        await deactivateSite(toggleTarget.id);
      } else {
        await activateSite(toggleTarget.id);
      }
      setToggleTarget(null);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setActionLoading(false);
    }
  }

  async function handleDelete() {
    if (!deleteTarget || deleteInput !== 'Delete') return;
    setActionLoading(true);
    setActionError(null);
    try {
      await deleteSite(deleteTarget.id);
      setDeleteTarget(null);
      setDeleteInput('');
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setActionLoading(false);
    }
  }

  const { data: siteTypes } = useSiteTypes();
  function getSiteTypeName(id: number): string {
    if (siteTypes) {
      const found = siteTypes.find((t) => t.id === id);
      if (found) return found.name;
    }
    // fallback: use site_type_name if backend provides it
    return 'Type ' + id;
  }

  const columns: Column<SiteOut>[] = [
    { key: 'code', header: 'Code', render: (r) => <code style={{ fontSize: '0.8rem' }}>{r.site_code}</code> },
    { key: 'name', header: 'Name', render: (r) => <b>{r.name}</b> },
    { key: 'type', header: 'Type', render: (r) => r.site_type_name ?? getSiteTypeName(r.site_type_id) },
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
    { key: 'client_name', header: 'Client', render: (r) => r.client_name ?? '-' },
    { key: 'created', header: 'Created', render: (r) => formatDate(r.created_at) },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div style={{ display: 'flex', gap: 4 }}>
          <Button
            variant={r.is_active ? 'secondary' : 'primary'}
            size='sm'
            onClick={(e) => { e.stopPropagation(); setToggleTarget(r); }}
          >
            {r.is_active ? 'Deactivate' : 'Activate'}
          </Button>
          <Button
            variant='danger'
            size='sm'
            onClick={(e) => { e.stopPropagation(); setDeleteTarget(r); setDeleteInput(''); }}
          >
            Delete
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Sites'
        subtitle='Manage construction sites'
        actions={<Button onClick={() => setCreateOpen(true)}>+ Add Site</Button>}
      />
      {(error || actionError) && <ErrorBanner message={error ?? actionError ?? ''} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          compact
          search={search}
          searchPlaceholder='Search sites...'
          selects={[{ key: 'status', label: 'Status', value: status, options: [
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
        {data && (
          <Pagination
            page={data.page}
            pageSize={data.page_size}
            total={data.total}
            totalPages={data.total_pages}
            onPageChange={setPage}
            onPageSizeChange={(size) => { setPageSize(size); setPage(1); }}
          />
        )}
      </div>

      {/* Add Site Modal */}
      {createOpen && (
        <SiteFormModal
          mode='create'
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}

      {/* Activate / Deactivate Confirm */}
      {toggleTarget && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>{toggleTarget.is_active ? 'Deactivate' : 'Activate'} Site</h3>
            <p>
              {toggleTarget.is_active
                ? `Deactivate "${toggleTarget.name}"? Historical records will be preserved.`
                : `Activate "${toggleTarget.name}"?`}
            </p>
            <div className='sites-dialog__actions'>
              <Button variant='ghost' onClick={() => setToggleTarget(null)} disabled={actionLoading}>Cancel</Button>
              <Button
                variant={toggleTarget.is_active ? 'danger' : 'primary'}
                onClick={() => void handleToggle()}
                disabled={actionLoading}
              >
                {actionLoading ? 'Processing...' : toggleTarget.is_active ? 'Deactivate' : 'Activate'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {/* Delete Confirm */}
      {deleteTarget && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>Delete Site</h3>
            <p>
              This will permanently delete <strong>{deleteTarget.name}</strong> and all associated data.
              This action cannot be undone.
            </p>
            <p style={{ marginTop: 'var(--space-3)', fontSize: 'var(--text-sm)', color: 'var(--color-text-secondary)' }}>
              Type <strong>Delete</strong> to confirm:
            </p>
            <input
              ref={deleteInputRef}
              className='form-input'
              style={{ marginTop: 'var(--space-2)' }}
              value={deleteInput}
              onChange={(e) => setDeleteInput(e.target.value)}
              placeholder='Type Delete to confirm'
              autoFocus
            />
            <div className='sites-dialog__actions'>
              <Button variant='ghost' onClick={() => { setDeleteTarget(null); setDeleteInput(''); }} disabled={actionLoading}>
                Cancel
              </Button>
              <Button
                variant='danger'
                onClick={() => void handleDelete()}
                disabled={actionLoading || deleteInput !== 'Delete'}
              >
                {actionLoading ? 'Deleting...' : 'Delete Site'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
