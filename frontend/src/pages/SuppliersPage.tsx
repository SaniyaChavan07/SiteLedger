import { useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { useSuppliers } from '../hooks/useSuppliers';
import type { SupplierOut } from '../types/models';
import { formatDate } from '../types/models';
import { SupplierFormModal } from './SupplierFormModal';
import './ManagementPage.css';

type ModalState =
  | { open: false }
  | { open: true; mode: 'create' }
  | { open: true; mode: 'edit'; supplier: SupplierOut };

export function SuppliersPage() {
  const { data, loading, error, reload } = useSuppliers();
  const [modal, setModal] = useState<ModalState>({ open: false });

  const columns: Column<SupplierOut>[] = [
    { key: 'name',    header: 'Name',    render: (r) => <strong>{r.name}</strong> },
    { key: 'contact', header: 'Contact', render: (r) => r.contact_name ?? '-' },
    { key: 'phone',   header: 'Phone',   render: (r) => r.phone ?? '-' },
    { key: 'email',   header: 'Email',   render: (r) => r.email ?? '-' },
    { key: 'gstin',   header: 'GSTIN',   render: (r) => r.gstin ?? '-' },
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
          onClick={(e) => { e.stopPropagation(); setModal({ open: true, mode: 'edit', supplier: r }); }}
        >
          Edit
        </Button>
      ),
    },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader
        title='Suppliers'
        subtitle='Manage supplier master data'
        actions={
          <Button onClick={() => setModal({ open: true, mode: 'create' })}>+ Add Supplier</Button>
        }
      />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <DataTable
          columns={columns}
          rows={data ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          emptyMessage='No suppliers yet.'
        />
      </div>
      {modal.open && (
        <SupplierFormModal
          mode={modal.mode}
          supplier={modal.mode === 'edit' ? modal.supplier : undefined}
          onClose={() => setModal({ open: false })}
          onSuccess={() => { setModal({ open: false }); reload(); }}
        />
      )}
    </div>
  );
}
