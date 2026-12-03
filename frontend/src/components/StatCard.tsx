import './StatCard.css';

type StatAccent = 'default' | 'success' | 'warning' | 'danger';

interface StatCardProps {
  label: string;
  value: string | number;
  unit?: string;
  accent?: StatAccent;
}

export function StatCard({ label, value, unit, accent = 'default' }: StatCardProps) {
  const cls = ['stat-card', accent !== 'default' ? 'stat-card--' + accent : '']
    .filter(Boolean)
    .join(' ');
  return (
    <div className={cls}>
      <p className='stat-card__label'>{label}</p>
      <p className='stat-card__value'>{value}</p>
      {unit && <p className='stat-card__unit'>{unit}</p>}
    </div>
  );
}
