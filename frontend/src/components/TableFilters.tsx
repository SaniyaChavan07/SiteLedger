import { useEffect, useState } from 'react';
import './TableFilters.css';

interface SelectFilter {
  key: string;
  label: string;
  value: string;
  options: ReadonlyArray<{ value: string; label: string }>;
}

interface TableFiltersProps {
  search?: string;
  searchPlaceholder?: string;
  selects?: SelectFilter[];
  onSearchChange?: (value: string) => void;
  onSelectChange?: (key: string, value: string) => void;
  onClear: () => void;
  compact?: boolean;
}

export function TableFilters({
  search = '',
  searchPlaceholder = 'Search...',
  selects = [],
  onSearchChange,
  onSelectChange,
  onClear,
  compact = false,
}: TableFiltersProps) {
  const [draft, setDraft] = useState(search);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (draft !== search) onSearchChange?.(draft);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [draft, onSearchChange, search]);

  const active = Boolean(search) || selects.some((filter) => Boolean(filter.value));
  return (
    <div className={['table-filters', compact ? 'table-filters--compact' : ''].filter(Boolean).join(' ')}>
      {onSearchChange && (
        <input
          className='form-input table-filters__search'
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          placeholder={searchPlaceholder}
          aria-label={searchPlaceholder}
        />
      )}
      {selects.map((filter) => (
        <select
          key={filter.key}
          className='form-select'
          value={filter.value}
          aria-label={filter.label}
          onChange={(event) => onSelectChange?.(filter.key, event.target.value)}
        >
          {filter.options.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
      ))}
      {active && <button type='button' className='table-filters__clear' onClick={() => { setDraft(''); onClear(); }}>Clear filters</button>}
    </div>
  );
}
