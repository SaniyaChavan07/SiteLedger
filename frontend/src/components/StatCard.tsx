import './StatCard.css';

type StatAccent = 'default' | 'success' | 'warning' | 'danger';

interface StatCardProps {
  label: string;
  value: string | number;
  unit?: string;
  accent?: StatAccent;
  icon?: string;
}

export function StatCard({ label, value, unit, accent = 'default', icon }: StatCardProps) {
  const cls = ['stat-card', accent !== 'default' ? 'stat-card--' + accent : '']
    .filter(Boolean)
    .join(' ');
  return (
    <div className={cls}>
      {icon && <span aria-hidden='true'>{icon}</span>}
      <p className='stat-card__label'>{label}</p>
      <p className='stat-card__value'>{value}</p>
      {unit && <p className='stat-card__unit'>{unit}</p>}
    </div>
  );
}
