import { useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { useUsers } from '../hooks/useUsers';
import type { UserOut } from '../types/models';
import { formatDate } from '../types/models';
import { UserFormModal } from './UserFormModal';
import './ManagementPage.css';

function roleLabel(role: string) {
  return role === 'ADMIN' ? 'Admin' : 'Site Operator';
}

export function UsersPage() {
  const { data, loading, error, reload } = useUsers();
  const [createOpen, setCreateOpen] = useState(false);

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
      render: () => (
        <Button
          variant='ghost'
          size='sm'
          disabled
          title='Deactivation not yet supported by the backend'
        >
          Deactivate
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
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <DataTable
          columns={columns}
          rows={data ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No users found.'
        />
      </div>
      {createOpen && (
        <UserFormModal
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}
    </div>
  );
}
