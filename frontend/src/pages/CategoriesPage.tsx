import { useCallback, useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listCategoriesPage, deleteCategory } from '../api/categoryApi';
import { useFetch } from '../hooks/useFetch';
import { useSiteTypes } from '../hooks/useSiteTypes';
import type { CategoryOut } from '../types/models';
import { CategoryFormModal } from './CategoryFormModal';
import { SiteTypeFormModal } from './SiteTypeFormModal';
import './ManagementPage.css';
import './CategoriesPage.css';

export function CategoriesPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const fetcher = useCallback(() => listCategoriesPage({
    page,
    page_size: pageSize,
    search: search || undefined,
  }), [page, pageSize, search]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search]);
  const { data: siteTypes } = useSiteTypes();

  const [createOpen, setCreateOpen] = useState(false);
  const [siteTypeOpen, setSiteTypeOpen] = useState(false);
  const [editTarget, setEditTarget] = useState<CategoryOut | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<CategoryOut | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionLoading, setActionLoading] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  function getSiteTypeName(id: number | null): string {
    if (id == null) return 'All Types';
    if (siteTypes) {
      const found = siteTypes.find((t) => t.id === id);
      if (found) return found.name;
    }
    return 'Type ' + id;
  }

  async function handleDelete() {
    if (!deleteTarget) return;
    setActionLoading(true);
    setActionError(null);
    try {
      await deleteCategory(deleteTarget.id);
      setDeleteTarget(null);
      setSuccessMsg(`Category "${deleteTarget.name}" deleted.`);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Delete failed');
    } finally {
      setActionLoading(false);
    }
  }

  // Offset for Sr.No based on current page
  const offset = (page - 1) * pageSize;

  const columns: Column<CategoryOut>[] = [
    {
      key: 'sr',
      header: 'Sr. No.',
      render: (_, index) => <span>{offset + (index ?? 0) + 1}</span>,
    },
    { key: 'name', header: 'Category Name', render: (r) => <strong>{r.name}</strong> },
    { key: 'desc', header: 'Description', render: (r) => r.description ?? '-' },
    {
      key: 'type',
      header: 'Site Type',
      render: (r) => getSiteTypeName(r.site_type_id),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (r) => (
        <div style={{ display: 'flex', gap: 4 }}>
          <Button
            variant='ghost'
            size='sm'
            onClick={(e) => { e.stopPropagation(); setEditTarget(r); setActionError(null); }}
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
        title='Categories'
        subtitle='Manage expense categories and site types'
        actions={
          <div style={{ display: 'flex', gap: 'var(--space-3)' }}>
            <Button variant='secondary' onClick={() => setSiteTypeOpen(true)}>+ Add Site Type</Button>
            <Button onClick={() => setCreateOpen(true)}>+ Add Category</Button>
          </div>
        }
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
          searchPlaceholder='Search categories...'
          selects={[]}
          onSearchChange={(value) => { setSearch(value); setPage(1); }}
          onSelectChange={() => undefined}
          onClear={() => { setSearch(''); setPage(1); }}
        />
        <DataTable
          columns={columns}
          rows={data?.items ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No categories yet. Click Add Category to create one.'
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

      {createOpen && (
        <CategoryFormModal
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); setSuccessMsg('Category created.'); reload(); }}
        />
      )}

      {editTarget && (
        <CategoryFormModal
          mode='edit'
          category={editTarget}
          onClose={() => setEditTarget(null)}
          onSuccess={() => { setEditTarget(null); setSuccessMsg('Category updated.'); reload(); }}
        />
      )}

      {siteTypeOpen && (
        <SiteTypeFormModal
          onClose={() => setSiteTypeOpen(false)}
          onSuccess={() => { setSiteTypeOpen(false); }}
        />
      )}

      {/* Delete confirm */}
      {deleteTarget && (
        <div className='sites-dialog-overlay'>
          <div className='sites-dialog'>
            <h3>Delete Category</h3>
            <p>
              Delete <strong>{deleteTarget.name}</strong>?
              If this category is used by existing expenses, deletion will be prevented.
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
