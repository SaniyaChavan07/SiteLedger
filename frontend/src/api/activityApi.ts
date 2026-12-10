import { apiFetch } from './apiClient';
import { queryString } from './query';
import type { ActivityEntry } from '../types/activity';
import type { Paginated, PaginationQuery } from '../types/pagination';

export interface ActivityQuery extends PaginationQuery {
  user_id?: number;
  action?: string;
  entity_type?: string;
  date_from?: string;
  date_to?: string;
  site_id?: number;
}

export function listActivity(query: ActivityQuery): Promise<Paginated<ActivityEntry>> {
  return apiFetch(`/api/v1/activity${queryString(query)}`);
}

