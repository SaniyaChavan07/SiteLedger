export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PaginationQuery {
  page?: number;
  page_size?: number;
  sort?: string;
  order?: 'asc' | 'desc';
}

