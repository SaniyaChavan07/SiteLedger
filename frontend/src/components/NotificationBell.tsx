import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth';
import { listNotifications, markNotificationRead, unreadNotificationCount } from '../api/notificationApi';
import { useFetch } from '../hooks/useFetch';
import './NotificationBell.css';

export function NotificationBell() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const countFetcher = useCallback(() => unreadNotificationCount(), []);
  const listFetcher = useCallback(() => listNotifications({ page: 1, page_size: 5, is_read: false }), []);
  const countState = useFetch(countFetcher);
  const listState = useFetch(listFetcher);
  const reloadCount = countState.reload;
  const reloadList = listState.reload;

  useEffect(() => {
    const interval = window.setInterval(() => {
      reloadCount();
      reloadList();
    }, 60_000);
    return () => window.clearInterval(interval);
  }, [reloadCount, reloadList]);

  useEffect(() => {
    function close(event: MouseEvent) {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  async function openNotification(id: number, entityType: string | null, entityId: number | null) {
    await markNotificationRead(id);
    countState.reload();
    listState.reload();
    setOpen(false);
    if (entityType === 'expense' && entityId) {
      navigate(user?.role === 'ADMIN' ? `/admin/expenses/${entityId}` : `/operator/my-expenses/${entityId}`);
    } else if (entityType === 'site' && entityId) {
      navigate(user?.role === 'ADMIN' ? `/admin/sites/${entityId}` : `/operator/sites/${entityId}`);
    }
  }

  return (
    <div className='notification-bell' ref={rootRef}>
      <button type='button' className='notification-bell__button' aria-label='Notifications' aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        <svg width='19' height='19' viewBox='0 0 24 24' fill='none' stroke='currentColor' strokeWidth='2'><path d='M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9' /><path d='M10 21h4' /></svg>
        {(countState.data?.count ?? 0) > 0 && <span className='notification-bell__badge'>{countState.data?.count}</span>}
      </button>
      {open && (
        <div className='notification-bell__menu'>
          <div className='notification-bell__header'><strong>Notifications</strong><button type='button' onClick={() => navigate(user?.role === 'ADMIN' ? '/admin/notifications' : '/operator/notifications')}>View all</button></div>
          {listState.loading ? <p>Loading...</p> : listState.error ? <p role='alert'>{listState.error}</p> : listState.data?.items.length ? (
            <div>{listState.data.items.map((item) => (
              <button type='button' className='notification-bell__item' key={item.id} onClick={() => void openNotification(item.id, item.entity_type, item.entity_id)}>
                <strong>{item.title}</strong><span>{item.message}</span>
              </button>
            ))}</div>
          ) : <p>No unread notifications.</p>}
        </div>
      )}
    </div>
  );
}
