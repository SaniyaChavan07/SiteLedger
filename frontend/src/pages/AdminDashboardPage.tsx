import { ErrorBanner, PageHeader, StatCard } from '../components';
import { useAdminDashboard } from '../hooks/useAdminDashboard';
import { formatINR } from '../types/models';
import './DashboardPage.css';

export function AdminDashboardPage() {
  const { data, loading, error, reload } = useAdminDashboard();

  const stats = [
    { label: 'Total Sites',        value: loading ? '-' : String(data?.total_sites ?? '-')      },
    { label: 'Active Sites',       value: loading ? '-' : String(data?.active_sites ?? '-')     },
    { label: 'Pending Approvals',  value: loading ? '-' : String(data?.pending_approval ?? '-') },
    {
      label: 'Approved Total',
      value: loading ? '-' : (data ? formatINR(data.approved_total) : '-'),
    },
    {
      label: 'Total Paid',
      value: loading ? '-' : (data ? formatINR(data.total_paid) : '-'),
    },
    {
      label: 'Outstanding',
      value: loading ? '-' : (data ? formatINR(data.total_outstanding) : '-'),
      accent: data && data.total_outstanding !== '0.00' && data.total_outstanding !== '0' ? 'danger' as const : 'default' as const,
    },
  ];

  return (
    <div>
      <PageHeader title='Dashboard' subtitle='Financial overview across all sites' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      <div className='dash-stats'>
        {stats.map((s) => (
          <StatCard key={s.label} label={s.label} value={s.value} accent={s.accent} />
        ))}
      </div>
    </div>
  );
}
