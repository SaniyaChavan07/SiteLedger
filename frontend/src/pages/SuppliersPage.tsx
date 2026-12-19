import { useCallback, useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listSuppliersPage, deleteSupplier } from '../api/supplierApi';
import { useFetch } from '../hooks/useFetch';
import type { SupplierOut } from '../types/models';
import { SupplierFormModal } from './SupplierFormModal';
import './ManagementPage.css';

type ModalState =
  | { open: false }
  | { open: true; mode: 'create' }
  | { open: true; mode: 'edit'; supplier: SupplierOut };

export function SuppliersPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const fetcher = useCallback(() => listSuppliersPage({
    page,
    page_size: pageSize,
    search: search || undefined,
    status: status === '' ? undefined : status === 'active',
  }), [page, pageSize, search, status]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search, status]);
  const [modal, setModal] = useState<ModalState>({ open: false });
  const [deleteTarget, setDeleteTarget] = useState<SupplierOut | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const offset = (page - 1) * pageSize;

  async function handleDelete() {
    if (!deleteTarget) return;
    setActionLoading(true);
    setActionError(null);
    try {
      await deleteSupplier(deleteTarget.id);
      setDeleteTarget(null);
      setSuccessMsg(`Supplier "${deleteTarget.name}" deleted.`);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setActionLoading(false);
    }
  }

  const columns: Column<SupplierOut>[] = [
    {
      key: 'sr',
      header: 'Sr. No.',
      render: (_, index) => <span>{offset + (index ?? 0) + 1}</span>,
    },
    { key: 'name', header: 'Supplier Name', render: (r) => <strong>{r.name}</strong> },
    { key: 'phone', header: 'Mobile Number', render: (r) => r.phone ?? '-' },
    { key: 'gstin', header: 'GSTIN', render: (r) => r.gstin ?? '-' },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div style={{ display: 'flex', gap: 4 }}>
          <Button
            variant='ghost'
            size='sm'
            onClick={(e) => { e.stopPropagation(); setModal({ open: true, mode: 'edit', supplier: r }); setActionError(null); }}
          >
            Edit
          </Button>
          <Button
            variant='danger'
            size='sm'
            onClick={(e) => { e.stopPropagation(); setDeleteTarget(r); setActionError(null); }}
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
        title='Suppliers'
        subtitle='Manage supplier master data'
        actions={<Button onClick={() => { setModal({ open: true, mode: 'create' }); setActionError(null); }}>+ Add Supplier</Button>}
      />
      {(error || actionError) && <ErrorBanner message={error ?? actionError ?? ''} onRetry={reload} />}
      {successMsg && (
        <div style={{ background: 'var(--color-approved-bg)', color: 'var(--color-approved)', padding: 'var(--space-3) var(--space-5)', borderRadius: 'var(--radius-md)', marginBottom: 'var(--space-4)', fontSize: 'var(--text-sm)' }}>
          {successMsg}
        </div>
      )}
      <div className='mgmt-section'>
        <TableFilters
          compact
          search={search}
          searchPlaceholder='Search suppliers...'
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
          emptyMessage='No suppliers yet. Click Add Supplier to create one.'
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

      {modal.open && (
        <SupplierFormModal
          mode={modal.mode}
          supplier={modal.mode === 'edit' ? modal.supplier : undefined}
          onClose={() => setModal({ open: false })}
          onSuccess={() => {
            setModal({ open: false });
            setSuccessMsg(modal.mode === 'create' ? 'Supplier created.' : 'Supplier updated.');
            reload();
          }}
        />
      )}

      {/* Delete confirm */}
      {deleteTarget && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>Delete Supplier</h3>
            <p>
              Delete <strong>{deleteTarget.name}</strong>?
              If this supplier is referenced by existing expenses, deletion will be prevented to protect historical records.
            </p>
            {actionError && (
              <p style={{ color: 'var(--color-rejected)', fontSize: 'var(--text-sm)', background: '#fff0f0', padding: 'var(--space-2) var(--space-3)', borderRadius: 'var(--radius-sm)' }}>
                {actionError}
              </p>
            )}
            <div className='sites-dialog__actions'>
              <Button variant='ghost' onClick={() => { setDeleteTarget(null); setActionError(null); }} disabled={actionLoading}>
                Cancel
              </Button>
              <Button variant='danger' onClick={() => void handleDelete()} disabled={actionLoading}>
                {actionLoading ? 'Deleting...' : 'Delete'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
