import type { ReactNode } from 'react';
import { EmptyState } from './EmptyState';
import './ChartCard.css';

interface ChartCardProps {
  title: string;
  summary: string;
  children: ReactNode;
  empty?: boolean;
}

export function ChartCard({ title, summary, children, empty = false }: ChartCardProps) {
  return (
    <section className='chart-card' aria-label={title}>
      <h3 className='chart-card__title'>{title}</h3>
      {empty ? <EmptyState message='No data for the selected filters.' /> : (
        <div className='chart-card__chart'>{children}</div>
      )}
      <p className='chart-card__summary'>{summary}</p>
    </section>
  );
}
