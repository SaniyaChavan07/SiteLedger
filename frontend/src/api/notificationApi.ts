import { apiFetch } from './apiClient';
import { queryString } from './query';
import type { NotificationOut } from '../types/notifications';
import type { Paginated, PaginationQuery } from '../types/pagination';

export interface NotificationQuery extends PaginationQuery {
  is_read?: boolean;
  event_type?: string;
}

export function listNotifications(query: NotificationQuery): Promise<Paginated<NotificationOut>> {
  return apiFetch(`/api/v1/notifications${queryString(query)}`);
}

export function unreadNotificationCount(): Promise<{ count: number }> {
  return apiFetch('/api/v1/notifications/unread-count');
}

export function markNotificationRead(id: number): Promise<NotificationOut> {
  return apiFetch(`/api/v1/notifications/${id}/read`, { method: 'POST' });
}

export function markAllNotificationsRead(): Promise<{ updated_count: number }> {
  return apiFetch('/api/v1/notifications/read-all', { method: 'POST' });
}

