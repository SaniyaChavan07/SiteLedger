import type { ReactNode } from 'react';
import { EmptyState } from './EmptyState';
import { Spinner } from './Spinner';
import './DataTable.css';

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T, index?: number) => ReactNode;
  width?: string;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  rows: T[];
  loading?: boolean;
  rowKey: (row: T) => string | number;
  onRowClick?: (row: T) => void;
  emptyMessage?: string;
}

export function DataTable<T>({
  columns,
  rows,
  loading = false,
  rowKey,
  onRowClick,
  emptyMessage = 'No records found.',
}: DataTableProps<T>) {
  if (loading) {
    return (
      <div className='data-table__loading'>
        <Spinner size={32} />
      </div>
    );
  }

  if (rows.length === 0) {
    return <EmptyState message={emptyMessage} />;
  }

  return (
    <div className='data-table__wrapper'>
      <table className='data-table'>
        <thead className='data-table__thead'>
          <tr>
            {columns.map((col) => (
              <th
                key={col.key}
                className='data-table__th'
                style={col.width ? { width: col.width } : undefined}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className='data-table__tbody'>
          {rows.map((row, index) => (
            <tr
              key={rowKey(row)}
              className={'data-table__tr' + (onRowClick ? ' data-table__tr--clickable' : '')}
              onClick={onRowClick ? () => onRowClick(row) : undefined}
            >
              {columns.map((col) => (
                <td key={col.key} className='data-table__td'>
                  {col.render(row, index)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
