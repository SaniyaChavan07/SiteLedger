import { ErrorBanner, PageHeader, StatCard } from '../components';
import { useOperatorDashboard } from '../hooks/useOperatorDashboard';
import './DashboardPage.css';

export function OperatorDashboardPage() {
  const { data, loading, error, reload } = useOperatorDashboard();

  const stats = [
    { label: 'Assigned Sites',    value: loading ? '-' : String(data?.assigned_sites ?? '-'),    accent: 'default' as const },
    { label: 'Draft',              value: loading ? '-' : String(data?.draft_expenses ?? '-'),    accent: 'default' as const },
    { label: 'Submitted',          value: loading ? '-' : String(data?.submitted_expenses ?? '-'), accent: 'default' as const },
    { label: 'Returned',           value: loading ? '-' : String(data?.returned_expenses ?? '-'),  accent: 'warning' as const },
    { label: 'Approved',           value: loading ? '-' : String(data?.approved_expenses ?? '-'),  accent: 'success' as const },
  ];

  return (
    <div>
      <PageHeader title='My Dashboard' subtitle='Track your site expenses and submissions' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='dash-stats'>
        {stats.map((s) => (
          <StatCard key={s.label} label={s.label} value={s.value} accent={s.accent} />
        ))}
      </div>
    </div>
  );
}
