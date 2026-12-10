import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, ConfirmDialog, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { deactivateUser, listUsersPage, reactivateUser } from '../api/userApi';
import { useFetch } from '../hooks/useFetch';
import type { UserOut } from '../types/models';
import { formatDate } from '../types/models';
import { UserFormModal } from './UserFormModal';
import './ManagementPage.css';

function roleLabel(role: string) {
  return role === 'ADMIN' ? 'Admin' : 'Site Operator';
}

export function UsersPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const fetcher = useCallback(() => listUsersPage({
    page,
    page_size: pageSize,
    search: search || undefined,
    status: status === '' ? undefined : status === 'active',
  }), [page, pageSize, search, status]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, search, status]);
  const [createOpen, setCreateOpen] = useState(false);
  const [selected, setSelected] = useState<UserOut | null>(null);
  const [updating, setUpdating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function updateStatus() {
    if (!selected) return;
    setUpdating(true);
    setActionError(null);
    try {
      if (selected.is_active) await deactivateUser(selected.id);
      else await reactivateUser(selected.id);
      setSelected(null);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to update user');
    } finally {
      setUpdating(false);
    }
  }

  const columns: Column<UserOut>[] = [
    { key: 'name',    header: 'Name',    render: (r) => r.full_name },
    { key: 'email',   header: 'Email',   render: (r) => r.email },
    { key: 'role',    header: 'Role',    render: (r) => roleLabel(r.role) },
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
      render: (r) => (
        <Button
          variant='ghost'
          size='sm'
          onClick={(event) => { event.stopPropagation(); setSelected(r); }}
        >
          {r.is_active ? 'Deactivate' : 'Reactivate'}
        </Button>
      ),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Users'
        subtitle='Manage admin and operator accounts'
        actions={<Button onClick={() => setCreateOpen(true)}>+ Add User</Button>}
      />
      {(error || actionError) && <ErrorBanner message={error ?? actionError ?? ''} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          search={search}
          searchPlaceholder='Search users'
          selects={[{ key: 'status', label: 'User status', value: status, options: [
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
          onRowClick={(r) => navigate(`/admin/users/${r.id}`)}
          emptyMessage='No users found.'
        />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
      {createOpen && (
        <UserFormModal
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}
      {selected && (
        <ConfirmDialog
          open
          title={selected.is_active ? 'Deactivate operator?' : 'Reactivate operator?'}
          message={selected.is_active ? 'The operator will lose access and active assignments will end. Historical records remain available.' : 'The operator will regain access, but previous assignments will not be restored.'}
          confirmLabel={updating ? 'Updating...' : selected.is_active ? 'Deactivate' : 'Reactivate'}
          confirmVariant={selected.is_active ? 'danger' : 'primary'}
          loading={updating}
          onConfirm={() => void updateStatus()}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  );
}
