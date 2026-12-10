import { useCallback, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, DataTable, ErrorBanner, PageHeader, Pagination, TableFilters } from '../components';
import type { Column } from '../components';
import { listNotifications, markAllNotificationsRead, markNotificationRead } from '../api/notificationApi';
import { useFetch } from '../hooks/useFetch';
import type { NotificationOut } from '../types/notifications';
import { formatDate } from '../types/models';
import './ManagementPage.css';

export function NotificationsPage() {
  const navigate = useNavigate();
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [readFilter, setReadFilter] = useState('');
  const fetcher = useCallback(() => listNotifications({
    page,
    page_size: pageSize,
    is_read: readFilter === '' ? undefined : readFilter === 'read',
  }), [page, pageSize, readFilter]);
  const { data, loading, error, reload } = useFetch(fetcher, [page, pageSize, readFilter]);
  const [actionError, setActionError] = useState<string | null>(null);

  async function openNotification(notification: NotificationOut) {
    if (!notification.is_read) {
      try {
        await markNotificationRead(notification.id);
        reload();
      } catch (err) {
        setActionError(err instanceof Error ? err.message : 'Unable to mark notification read');
      }
    }
    if (notification.entity_type === 'expense' && notification.entity_id) {
      navigate(`/operator/my-expenses/${notification.entity_id}`);
    } else if (notification.entity_type === 'site' && notification.entity_id) {
      navigate(`/admin/sites/${notification.entity_id}`);
    }
  }

  async function markAll() {
    try {
      await markAllNotificationsRead();
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Unable to mark notifications read');
    }
  }

  const columns: Column<NotificationOut>[] = [
    { key: 'status', header: 'Status', render: (row) => <span className={'badge ' + (row.is_read ? 'badge--inactive' : 'badge--active')}>{row.is_read ? 'Read' : 'Unread'}</span> },
    { key: 'title', header: 'Notification', render: (row) => <div><strong>{row.title}</strong><div>{row.message}</div></div> },
    { key: 'date', header: 'Date', render: (row) => formatDate(row.created_at) },
    { key: 'action', header: '', render: (row) => <Button size='sm' variant='ghost' onClick={() => void openNotification(row)}>Open</Button> },
  ];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Notifications' subtitle='Updates relevant to your account' actions={<Button variant='secondary' onClick={() => void markAll()}>Mark all read</Button>} />
      {(error || actionError) && <ErrorBanner message={error ?? actionError ?? ''} onRetry={reload} />}
      <div className='mgmt-section'>
        <TableFilters
          selects={[{ key: 'read', label: 'Read status', value: readFilter, options: [
            { value: '', label: 'All notifications' },
            { value: 'unread', label: 'Unread' },
            { value: 'read', label: 'Read' },
          ] }]}
          onSelectChange={(_, value) => { setReadFilter(value); setPage(1); }}
          onClear={() => { setReadFilter(''); setPage(1); }}
        />
        <DataTable columns={columns} rows={data?.items ?? []} loading={loading} rowKey={(row) => row.id} emptyMessage='No notifications yet.' />
        {data && <Pagination page={data.page} pageSize={data.page_size} total={data.total} totalPages={data.total_pages} onPageChange={setPage} onPageSizeChange={(size) => { setPageSize(size); setPage(1); }} />}
      </div>
    </div>
  );
}
