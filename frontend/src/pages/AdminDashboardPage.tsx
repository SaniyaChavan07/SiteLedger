import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ErrorBanner, PageHeader, StatCard } from '../components';
import { fetchAdminDashboard, fetchAdminSiteCards, fetchRecentExpenses, fetchRecentPayments } from '../api/dashboardApi';
import type { AdminDashboardData, RecentExpenseData, RecentPaymentData, SiteCardData } from '../types/dashboard';
import { formatCurrency } from '../utils/currency';
import './DashboardPage.css';

export function AdminDashboardPage() {
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [sites, setSites] = useState<SiteCardData[]>([]);
  const [expenses, setExpenses] = useState<RecentExpenseData[]>([]);
  const [payments, setPayments] = useState<RecentPaymentData[]>([]);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const [kpi, siteCards, recentExpenses, recentPayments] = await Promise.all([
        fetchAdminDashboard(),
        fetchAdminSiteCards(),
        fetchRecentExpenses(),
        fetchRecentPayments(),
      ]);
      setData(kpi);
      setSites(siteCards);
      setExpenses(recentExpenses);
      setPayments(recentPayments);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    }
  }

  useEffect(() => { void load(); }, []);

  return (
    <div>
      <PageHeader title='Dashboard' subtitle='Financial overview across all sites' />
      {error && <ErrorBanner message={error} onRetry={() => void load()} />}
      <div className='dash-stats'>
        <StatCard label='Total Sites' value={data ? String(data.total_sites) : '-'} />
        <StatCard label='Total Expenses' value={data ? formatCurrency(data.total_expenses) : '-'} />
        <StatCard label='Total Paid' value={data ? formatCurrency(data.total_paid) : '-'} />
        <StatCard label='Outstanding' value={data ? formatCurrency(data.total_outstanding) : '-'} accent='danger' />
      </div>

      <h2 className='dashboard-section-title'>Sites</h2>
      <div className='site-card-grid'>
        {sites.map((site) => {
          const budget = Number(site.budget);
          const utilization = Number(site.budget_utilization);
          return (
            <article className='site-card' key={site.site_id}>
              <div className='site-card__header'>
                <div><strong>{site.site_name}</strong><div className='site-card__code'>{site.site_code}</div></div>
                <Link to={`/admin/sites/${site.site_id}`}>View details</Link>
              </div>
              {budget <= 0
                ? <div className='budget-not-set'>Budget Not Set</div>
                : <>
                    <div className='budget-bar'><span style={{ width: `${Math.min(utilization, 100)}%` }} /></div>
                    <div className='site-card__meta'>
                      <span>{utilization.toFixed(1)}% utilised</span>
                      <span>{formatCurrency(site.remaining_budget)} remaining</span>
                    </div>
                  </>}
              {site.is_over_budget && <div className='over-budget'>Over budget by {formatCurrency(site.over_budget_amount)}</div>}
              <div className='site-card__totals'>
                <span>Paid <strong>{formatCurrency(site.total_paid)}</strong></span>
                <span>Outstanding <strong>{formatCurrency(site.outstanding)}</strong></span>
              </div>
            </article>
          );
        })}
      </div>

      {sites.some((site) => site.is_over_budget || (Number(site.budget) > 0 && Number(site.budget_utilization) >= 80)) && (
        <section className='budget-attention'>
          <h2>Budget Attention</h2>
          {sites.filter((site) => site.is_over_budget || (Number(site.budget) > 0 && Number(site.budget_utilization) >= 80)).map((site) =>
            <div key={site.site_id}>{site.site_name}: {site.is_over_budget ? `over by ${formatCurrency(site.over_budget_amount)}` : `${Number(site.budget_utilization).toFixed(1)}% utilised`}</div>)}
        </section>
      )}

      <section className='dash-table-card'>
        <div className='dash-table-card__header'><h2 className='dash-table-card__title'>Recent Expenses</h2></div>
        <div className='dash-table-wrapper'><table className='dash-table'><thead><tr><th>Expense</th><th>Date</th><th>Site</th><th>Supplier</th><th>Amount</th><th>Paid</th><th>Outstanding</th><th></th></tr></thead>
          <tbody>{expenses.map((expense) => <tr key={expense.expense_id}><td>{expense.expense_number}</td><td>{new Date(expense.created_at).toLocaleDateString('en-IN')}</td><td>{expense.site_name}</td><td>{expense.supplier_name}</td><td>{formatCurrency(expense.total_amount)}</td><td>{formatCurrency(expense.total_paid)}</td><td>{formatCurrency(expense.outstanding)}</td><td><Link to={`/admin/sites/${expense.site_id}`}>View</Link></td></tr>)}</tbody></table></div>
      </section>

      <section className='dash-table-card'>
        <div className='dash-table-card__header'><h2 className='dash-table-card__title'>Recent Payments</h2></div>
        <div className='dash-table-wrapper'><table className='dash-table'><thead><tr><th>Payment ID</th><th>Date</th><th>Site</th><th>Expense</th><th>Supplier</th><th>Amount</th><th>Method</th><th></th></tr></thead>
          <tbody>{payments.map((payment) => <tr key={payment.payment_id}><td>{payment.payment_id}</td><td>{new Date(payment.payment_date).toLocaleDateString('en-IN')}</td><td>{payment.site_name}</td><td>{payment.expense_number}</td><td>{payment.supplier_name}</td><td>{formatCurrency(payment.amount)}</td><td>{payment.payment_mode}</td><td><Link to={`/admin/sites/${payment.site_id}`}>View</Link></td></tr>)}</tbody></table></div>
      </section>
    </div>
  );
}
