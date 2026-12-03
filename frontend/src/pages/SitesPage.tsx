import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { useSites } from '../hooks/useSites';
import type { SiteOut } from '../types/models';
import { formatDate, formatINR, siteTypeName } from '../types/models';
import { SiteFormModal } from './SiteFormModal';
import './ManagementPage.css';

export function SitesPage() {
  const { data, loading, error, reload } = useSites();
  const [createOpen, setCreateOpen] = useState(false);
  const navigate = useNavigate();

  const columns: Column<SiteOut>[] = [
    { key: 'code', header: 'Code', render: (r) => r.site_code },
    { key: 'name', header: 'Name', render: (r) => <strong>{r.name}</strong> },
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
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='mgmt-section'>
        <DataTable
          columns={columns}
          rows={data ?? []}
          loading={loading}
          rowKey={(r) => r.id}
          onRowClick={(r) => navigate('/admin/sites/' + r.id)}
          emptyMessage='No sites yet. Click Add Site to create one.'
        />
      </div>
      {createOpen && (
        <SiteFormModal
          mode='create'
          onClose={() => setCreateOpen(false)}
          onSuccess={() => { setCreateOpen(false); reload(); }}
        />
      )}
    </div>
  );
}
