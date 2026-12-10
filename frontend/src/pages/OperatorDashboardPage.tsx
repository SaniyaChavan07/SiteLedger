import { useMemo, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ChartCard, ErrorBanner, PageHeader, StatCard } from '../components';
import { useOperatorCharts, useOperatorDashboard } from '../hooks/useOperatorDashboard';
import './DashboardPage.css';

export function OperatorDashboardPage() {
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const filters = useMemo(() => ({ date_from: dateFrom || undefined, date_to: dateTo || undefined }), [dateFrom, dateTo]);
  const { data, loading, error, reload } = useOperatorDashboard(filters);
  const charts = useOperatorCharts(filters);

  const stats = [
    { label: 'Assigned Sites',    value: loading ? '-' : String(data?.assigned_sites ?? '-'),    accent: 'default' as const },
    { label: 'Total Expenses',    value: loading ? '-' : String(data?.total_expenses ?? '-'),    accent: 'default' as const },
    { label: 'Draft',              value: loading ? '-' : String(data?.draft_expenses ?? '-'),    accent: 'default' as const },
    { label: 'Submitted',          value: loading ? '-' : String(data?.submitted_expenses ?? '-'), accent: 'default' as const },
    { label: 'Returned',           value: loading ? '-' : String(data?.returned_expenses ?? '-'),  accent: 'warning' as const },
    { label: 'Approved',           value: loading ? '-' : String(data?.approved_expenses ?? '-'),  accent: 'success' as const },
  ];

  return (
    <div>
      <PageHeader title='My Dashboard' subtitle='Track your site expenses and submissions' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      {charts.error && <ErrorBanner message={charts.error} onRetry={charts.reload} />}
      <div className='dashboard-filters'>
        <label>From<input type='date' value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} /></label>
        <label>To<input type='date' value={dateTo} onChange={(event) => setDateTo(event.target.value)} /></label>
      </div>
      <div className='dash-stats'>
        {stats.map((s) => (
          <StatCard key={s.label} label={s.label} value={s.value} accent={s.accent} />
        ))}
      </div>
      <div className='dashboard-charts'>
        <ChartCard title='Expenses by status' summary='Your expense count by approval status.' empty={!charts.data?.expenses_by_status.length}>
          <ResponsiveContainer><BarChart data={charts.data?.expenses_by_status ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='status' /><YAxis /><Tooltip /><Bar dataKey='count' fill='#2563eb' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Expense activity' summary='Expenses created per month.' empty={!charts.data?.expense_activity_over_time.length}>
          <ResponsiveContainer><LineChart data={charts.data?.expense_activity_over_time ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='month' /><YAxis /><Tooltip /><Line type='monotone' dataKey='count' stroke='#16a34a' /></LineChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Expenses by site' summary='Your expense counts for assigned sites.' empty={!charts.data?.expenses_by_site.length}>
          <ResponsiveContainer><BarChart data={charts.data?.expenses_by_site ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='site_name' /><YAxis /><Tooltip /><Bar dataKey='count' fill='#7c3aed' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Category distribution' summary='Your expense counts by category.' empty={!charts.data?.category_distribution.length}>
          <ResponsiveContainer><BarChart data={charts.data?.category_distribution ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='category_name' /><YAxis /><Tooltip /><Bar dataKey='count' fill='#f59e0b' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Submission and approval trend' summary='Monthly submission and approval activity.' empty={!charts.data?.submission_approval_trend.length}>
          <ResponsiveContainer><LineChart data={charts.data?.submission_approval_trend ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='month' /><YAxis /><Tooltip /><Legend /><Line type='monotone' dataKey='submitted_count' stroke='#2563eb' /><Line type='monotone' dataKey='approved_count' stroke='#16a34a' /></LineChart></ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}
