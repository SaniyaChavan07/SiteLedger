import { useCallback } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { getUserDetail } from '../api/userApi';
import { useFetch } from '../hooks/useFetch';
import type { AssignmentOut } from '../types/models';
import { formatDate } from '../types/models';
import './ManagementPage.css';

export function UserDetailPage() {
  const { userId } = useParams<{ userId: string }>();
  const navigate = useNavigate();
  const id = Number(userId);
  const fetcher = useCallback(() => getUserDetail(id), [id]);
  const { data, loading, error, reload } = useFetch(fetcher, [id]);

  const columns: Column<AssignmentOut>[] = [
    { key: 'site', header: 'Site', render: (row) => row.site_name ?? `Site #${row.site_id}` },
    { key: 'assigned', header: 'Assigned', render: (row) => formatDate(row.assigned_at) },
    { key: 'ended', header: 'Ended', render: (row) => row.ended_at ? formatDate(row.ended_at) : '—' },
    { key: 'status', header: 'Status', render: (row) => <span className={'badge ' + (row.is_active ? 'badge--active' : 'badge--inactive')}>{row.is_active ? 'Active' : 'Ended'}</span> },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader title={data?.full_name ?? 'User details'} subtitle={data?.email ?? ''} actions={<Button variant='ghost' onClick={() => navigate(-1)}>← Back</Button>} />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      {data && (
        <>
          <div className='mgmt-stats'>
            <div className='stat-card'><span className='stat-card__label'>Role</span><strong>{data.role === 'ADMIN' ? 'Admin' : 'Site Operator'}</strong></div>
            <div className='stat-card'><span className='stat-card__label'>Status</span><strong>{data.is_active ? 'Active' : 'Inactive'}</strong></div>
            <div className='stat-card'><span className='stat-card__label'>Created</span><strong>{formatDate(data.created_at)}</strong></div>
          </div>
          <div className='mgmt-section'>
            <div className='mgmt-section__header'><h3 className='mgmt-section__title'>Current assignments</h3></div>
            <DataTable columns={columns} rows={data.current_assignments} loading={loading} rowKey={(row) => row.id} emptyMessage='No active assignments.' />
          </div>
          <div className='mgmt-section'>
            <div className='mgmt-section__header'><h3 className='mgmt-section__title'>Assignment history</h3></div>
            <DataTable columns={columns} rows={data.assignment_history} loading={loading} rowKey={(row) => row.id} emptyMessage='No assignment history.' />
          </div>
        </>
      )}
    </div>
  );
}
