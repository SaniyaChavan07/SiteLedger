import { useMemo, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChartCard, ErrorBanner, PageHeader, StatCard } from '../components';
import { useAdminCharts, useAdminDashboard } from '../hooks/useAdminDashboard';
import { formatCurrency } from '../utils/currency';
import './DashboardPage.css';

const COLORS = ['#2563eb', '#16a34a', '#f59e0b', '#dc2626', '#7c3aed', '#0891b2'];

export function AdminDashboardPage() {
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const filters = useMemo(() => ({
    date_from: dateFrom || undefined,
    date_to: dateTo || undefined,
  }), [dateFrom, dateTo]);
  const { data, loading, error, reload } = useAdminDashboard(filters);
  const charts = useAdminCharts(filters);

  const stats = [
    { label: 'Total Sites', value: data?.total_sites ?? '-' },
    { label: 'Active Sites', value: data?.active_sites ?? '-' },
    { label: 'Inactive Sites', value: data?.inactive_sites ?? '-' },
    { label: 'Operators', value: data?.total_operators ?? '-' },
    { label: 'Pending Approvals', value: data?.pending_approval ?? '-' },
    { label: 'Approved Total', value: data ? formatCurrency(data.approved_total) : '-' },
    { label: 'Total Paid', value: data ? formatCurrency(data.total_paid) : '-' },
    { label: 'Outstanding', value: data ? formatCurrency(data.total_outstanding) : '-', accent: 'danger' as const },
  ];
  const chartData = charts.data;

  return (
    <div>
      <PageHeader title='Dashboard' subtitle='Financial overview across all sites' />
      {error && <ErrorBanner message={error} onRetry={reload} />}
      {charts.error && <ErrorBanner message={charts.error} onRetry={charts.reload} />}
      <div className='dashboard-filters'>
        <label>From<input type='date' value={dateFrom} onChange={(event) => setDateFrom(event.target.value)} /></label>
        <label>To<input type='date' value={dateTo} onChange={(event) => setDateTo(event.target.value)} /></label>
      </div>
      <div className='dash-stats'>
        {stats.map((s) => (
          <StatCard key={s.label} label={s.label} value={loading ? '-' : s.value} accent={s.accent} />
        ))}
      </div>
      <div className='dashboard-charts'>
        <ChartCard title='Expenses by category' summary='Approved and unapproved expenses grouped by category.' empty={!chartData?.expenses_by_category.length}>
          <ResponsiveContainer><PieChart><Pie data={chartData?.expenses_by_category ?? []} dataKey='total_amount' nameKey='category_name' outerRadius={90}>
            {(chartData?.expenses_by_category ?? []).map((entry, index) => <Cell key={entry.category_name} fill={COLORS[index % COLORS.length]} />)}
          </Pie><Tooltip formatter={(value) => formatCurrency(Number(value))} /><Legend /></PieChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Monthly expense trend' summary='Monthly totals from the selected period.' empty={!chartData?.monthly_expense_trends.length}>
          <ResponsiveContainer><LineChart data={chartData?.monthly_expense_trends ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='month' /><YAxis tickFormatter={(value) => `₹${value}`} /><Tooltip formatter={(value) => formatCurrency(Number(value))} /><Line type='monotone' dataKey='total_amount' stroke='#2563eb' /></LineChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Site expenditure' summary='Expense totals by site.' empty={!chartData?.site_wise_expenditure.length}>
          <ResponsiveContainer><BarChart data={chartData?.site_wise_expenditure ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='site_name' /><YAxis tickFormatter={(value) => `₹${value}`} /><Tooltip formatter={(value) => formatCurrency(Number(value))} /><Bar dataKey='total_amount' fill='#16a34a' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Supplier expenses' summary='Expense totals by supplier.' empty={!chartData?.supplier_wise_expenses.length}>
          <ResponsiveContainer><BarChart data={chartData?.supplier_wise_expenses ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='supplier_name' /><YAxis tickFormatter={(value) => `₹${value}`} /><Tooltip formatter={(value) => formatCurrency(Number(value))} /><Bar dataKey='total_amount' fill='#7c3aed' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Approval distribution' summary='Expense counts by approval status.' empty={!chartData?.approval_distribution.length}>
          <ResponsiveContainer><BarChart data={chartData?.approval_distribution ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='status' /><YAxis /><Tooltip /><Bar dataKey='count' fill='#f59e0b' /></BarChart></ResponsiveContainer>
        </ChartCard>
        <ChartCard title='Monthly payments' summary='Recorded payments by month.' empty={!chartData?.monthly_payment_trends.length}>
          <ResponsiveContainer><LineChart data={chartData?.monthly_payment_trends ?? []}><CartesianGrid strokeDasharray='3 3' /><XAxis dataKey='month' /><YAxis tickFormatter={(value) => `₹${value}`} /><Tooltip formatter={(value) => formatCurrency(Number(value))} /><Line type='monotone' dataKey='total_amount' stroke='#dc2626' /></LineChart></ResponsiveContainer>
        </ChartCard>
      </div>
    </div>
  );
}
