import './Pagination.css';

interface PaginationProps {
  page: number;
  pageSize: number;
  total: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
}

export function Pagination({
  page,
  pageSize,
  total,
  totalPages,
  onPageChange,
  onPageSizeChange,
}: PaginationProps) {
  if (total === 0) return null;
  const pages = Array.from({ length: Math.min(totalPages, 7) }, (_, index) => {
    const start = Math.max(1, Math.min(page - 3, totalPages - 6));
    return start + index;
  });

  return (
    <div className='pagination'>
      <span className='pagination__summary'>{total} records</span>
      <label className='pagination__size'>
        Rows
        <select value={pageSize} onChange={(event) => onPageSizeChange(Number(event.target.value))}>
          {[10, 25, 50].map((size) => <option key={size} value={size}>{size}</option>)}
        </select>
      </label>
      <div className='pagination__buttons'>
        <button type='button' disabled={page <= 1} onClick={() => onPageChange(1)}>First</button>
        <button type='button' disabled={page <= 1} onClick={() => onPageChange(page - 1)}>Previous</button>
        {pages.map((number) => (
          <button
            type='button'
            key={number}
            className={number === page ? 'pagination__button--active' : undefined}
            aria-current={number === page ? 'page' : undefined}
            onClick={() => onPageChange(number)}
          >
            {number}
          </button>
        ))}
        <button type='button' disabled={page >= totalPages} onClick={() => onPageChange(page + 1)}>Next</button>
        <button type='button' disabled={page >= totalPages} onClick={() => onPageChange(totalPages)}>Last</button>
      </div>
    </div>
  );
}
