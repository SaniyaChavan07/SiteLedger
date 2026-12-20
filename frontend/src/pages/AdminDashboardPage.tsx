import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ErrorBanner, PageHeader, StatCard } from '../components';
import { fetchAdminDashboard, fetchAdminSiteCards, fetchRecentExpenses, fetchRecentPayments } from '../api/dashboardApi';
import type { AdminDashboardData, RecentExpenseData, RecentPaymentData, SiteCardData } from '../types/dashboard';
import { formatINR } from '../types/models';
import { useLanguage } from '../i18n/LanguageContext';
import './DashboardPage.css';

const PAGE_SIZE = 10;

function Pagination({
  page, pages, onPage,
}: { page: number; pages: number; onPage: (p: number) => void }) {
  if (pages <= 1) return null;
  const nums: number[] = [];
  for (let i = 1; i <= pages; i++) nums.push(i);
  return (
    <div className='dash-pagination'>
      <button className='dash-page-btn' disabled={page === 1} onClick={() => onPage(page - 1)}>‹</button>
      {nums.map((n) => (
        <button
          key={n}
          className={`dash-page-btn${n === page ? ' dash-page-btn--active' : ''}`}
          onClick={() => onPage(n)}
        >{n}</button>
      ))}
      <button className='dash-page-btn' disabled={page === pages} onClick={() => onPage(page + 1)}>›</button>
    </div>
  );
}

export function AdminDashboardPage() {
  const { t } = useLanguage();
  const [data, setData] = useState<AdminDashboardData | null>(null);
  const [sites, setSites] = useState<SiteCardData[]>([]);
  const [expenses, setExpenses] = useState<RecentExpenseData[]>([]);
  const [payments, setPayments] = useState<RecentPaymentData[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [dismissedWarnings, setDismissedWarnings] = useState<Set<number>>(new Set());

  const [expensePage, setExpensePage] = useState(1);
  const [paymentPage, setPaymentPage] = useState(1);
  const [expenseSearch, setExpenseSearch] = useState('');
  const [paymentSearch, setPaymentSearch] = useState('');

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

  useEffect(() => {
    let active = true;

    Promise.all([
      fetchAdminDashboard(),
      fetchAdminSiteCards(),
      fetchRecentExpenses(),
      fetchRecentPayments(),
    ]).then(([kpi, siteCards, recentExpenses, recentPayments]) => {
      if (!active) return;
      setData(kpi);
      setSites(siteCards);
      setExpenses(recentExpenses);
      setPayments(recentPayments);
      setError(null);
    }).catch((err) => {
      if (active) setError(err instanceof Error ? err.message : 'Failed to load dashboard');
    });

    return () => {
      active = false;
    };
  }, []);

  const filteredExpenses = expenses.filter((e) =>
    !expenseSearch ||
    e.expense_number.toLowerCase().includes(expenseSearch.toLowerCase()) ||
    e.site_name.toLowerCase().includes(expenseSearch.toLowerCase()) ||
    e.supplier_name.toLowerCase().includes(expenseSearch.toLowerCase())
  );
  const filteredPayments = payments.filter((p) =>
    !paymentSearch ||
    p.expense_number.toLowerCase().includes(paymentSearch.toLowerCase()) ||
    p.site_name.toLowerCase().includes(paymentSearch.toLowerCase()) ||
    p.supplier_name.toLowerCase().includes(paymentSearch.toLowerCase())
  );

  const expensePages = Math.max(1, Math.ceil(filteredExpenses.length / PAGE_SIZE));
  const paymentPages = Math.max(1, Math.ceil(filteredPayments.length / PAGE_SIZE));
  const pagedExpenses = filteredExpenses.slice((expensePage - 1) * PAGE_SIZE, expensePage * PAGE_SIZE);
  const pagedPayments = filteredPayments.slice((paymentPage - 1) * PAGE_SIZE, paymentPage * PAGE_SIZE);

  const overBudgetSites = sites.filter((s) => s.is_over_budget && !dismissedWarnings.has(s.site_id));

  return (
    <div>
      <PageHeader title={t.dashboard} subtitle={t.financialOverview} />
      {error && <ErrorBanner message={error} onRetry={() => void load()} />}

      {/* KPI Cards */}
      <div className='dash-stats'>
        <StatCard label={t.totalSites} value={data ? String(data.total_sites) : '-'}/>
        <StatCard label={t.totalExpenses} value={data ? formatINR(data.total_expenses) : '-'}/>
        <StatCard label={t.totalPaid} value={data ? formatINR(data.total_paid) : '-'} />
        <StatCard label={t.outstanding} value={data ? formatINR(data.total_outstanding) : '-'} />
      </div>

      {/* Over-budget warnings */}
      {overBudgetSites.map((site) => (
        <div key={site.site_id} className='over-budget-warning'>
          <span>
            ⚠ <strong>{site.site_name}</strong> {t.overBudgetWarning}{' '}
            <strong style={{ color: 'var(--color-rejected)' }}>{formatINR(site.over_budget_amount)}</strong>
          </span>
          <button
            className='over-budget-warning__close'
            onClick={() => setDismissedWarnings((prev) => new Set([...prev, site.site_id]))}
            aria-label={t.dismiss}
          >✕</button>
        </div>
      ))}

      {/* Sites Grid */}
      <h2 className='dashboard-section-title'>{t.sites}</h2>
      <div className='site-card-grid'>
        {sites.map((site) => {
          const budget = Number(site.budget);
          const utilization = Number(site.budget_utilization);
          return (
            <article className='site-card' key={site.site_id}>
              {/* Gradient header */}
              <div className='site-card__header'>
                <div>
                  <div className='site-card__name'>{site.site_name}</div>
                  <span className='site-card__code'>{site.site_code}</span>
                  {site.address && <div className='site-card__address'>{site.address}</div>}
                </div>
                <span className={`site-card__status${site.is_active ? ' site-card__status--active' : ''}`}>
                  {site.is_active ? t.active : t.inactive}
                </span>
              </div>

              {/* Body */}
              <div className='site-card__body'>
                <div className='site-card__metrics'>
                  <div className='site-card__metric'>
                    <span>{t.totalExpensesLabel}</span>
                    <strong>{formatINR(site.total_expenses)}</strong>
                  </div>
                  <div className='site-card__metric'>
                    <span>{t.totalPaidLabel}</span>
                    <strong>{formatINR(site.total_paid)}</strong>
                  </div>
                  <div className='site-card__metric'>
                    <span>{t.outstandingLabel}</span>
                    <strong style={{ color: Number(site.outstanding) > 0 ? 'var(--color-rejected)' : undefined }}>
                      {formatINR(site.outstanding)}
                    </strong>
                  </div>
                </div>

                {budget > 0 ? (
                  <div className='site-card__budget'>
                    <div className='site-card__budget-labels'>
                      <span>{t.budgetUtilization}</span>
                      <span>{Math.round(utilization)}%</span>
                    </div>
                    <div className='budget-bar'>
                      <span style={{
                        width: `${Math.min(utilization, 100)}%`,
                        background: site.is_over_budget ? 'linear-gradient(90deg,#dc2626,#f87171)' : undefined,
                      }} />
                    </div>
                    <div className='site-card__budget-sub'>
                      <span>{formatINR(site.total_expenses)} {t.spent}</span>
                      <span>{formatINR(site.budget)} {t.budget}</span>
                    </div>
                    {site.is_over_budget && (
                      <div className='site-card__over-budget'>
                        {t.overBudgetBy} {formatINR(site.over_budget_amount)}
                      </div>
                    )}
                  </div>
                ) : (
                  <div className='site-card__no-budget'>{t.noBudget}</div>
                )}
              </div>

              <div className='site-card__footer'>
                <Link to={`/admin/sites/${site.site_id}`} className='site-card__view-btn'>
                  {t.viewDetails} →
                </Link>
              </div>
            </article>
          );
        })}
        {sites.length === 0 && !error && (
          <p style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>{t.noSites}</p>
        )}
      </div>

      {/* Recent Expenses */}
      <section className='dash-table-card'>
        <div className='dash-table-card__header'>
          <h2 className='dash-table-card__title'>{t.recentExpenses}</h2>
          <input
            className='dash-search'
            placeholder={t.searchExpenses}
            value={expenseSearch}
            onChange={(e) => { setExpenseSearch(e.target.value); setExpensePage(1); }}
          />
        </div>
        <div className='dash-table-wrapper'>
          <table className='dash-table'>
            <thead>
              <tr>
                <th>{t.expenseNo}</th>
                <th>{t.date}</th>
                <th>{t.site}</th>
                <th>{t.supplier}</th>
                <th>{t.amount}</th>
                <th>{t.paid}</th>
                <th>{t.outstanding}</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {pagedExpenses.length === 0 ? (
                <tr><td colSpan={8} className='dash-table__empty'>{t.noExpenses}</td></tr>
              ) : pagedExpenses.map((expense) => (
                <tr key={expense.expense_id}>
                  <td><code style={{ fontSize: '0.8rem' }}>{expense.expense_number}</code></td>
                  <td>{new Date(expense.created_at).toLocaleDateString('en-IN')}</td>
                  <td>{expense.site_name}</td>
                  <td>{expense.supplier_name}</td>
                  <td>{formatINR(expense.total_amount)}</td>
                  <td>{formatINR(expense.total_paid)}</td>
                  <td style={{ color: Number(expense.outstanding) > 0 ? 'var(--color-rejected)' : undefined }}>
                    {formatINR(expense.outstanding)}
                  </td>
                  <td>
                    <Link
                      to={`/admin/sites/${expense.site_id}`}
                      style={{
                        fontSize: 'var(--text-xs)',
                        fontWeight: 'var(--fw-semibold)',
                        color: 'var(--color-primary)',
                        padding: '4px 10px',
                        border: '1px solid var(--color-primary)',
                        borderRadius: 'var(--radius-sm)',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {t.view}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination page={expensePage} pages={expensePages} onPage={setExpensePage} />
      </section>

      {/* Recent Payments */}
      <section className='dash-table-card'>
        <div className='dash-table-card__header'>
          <h2 className='dash-table-card__title'>{t.recentPayments}</h2>
          <input
            className='dash-search'
            placeholder={t.searchPayments}
            value={paymentSearch}
            onChange={(e) => { setPaymentSearch(e.target.value); setPaymentPage(1); }}
          />
        </div>
        <div className='dash-table-wrapper'>
          <table className='dash-table'>
            <thead>
              <tr>
                <th>{t.date}</th>
                <th>{t.site}</th>
                <th>{t.expenseNo}</th>
                <th>{t.supplier}</th>
                <th>{t.amount}</th>
                <th>{t.method}</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {pagedPayments.length === 0 ? (
                <tr><td colSpan={7} className='dash-table__empty'>{t.noPayments}</td></tr>
              ) : pagedPayments.map((payment) => (
                <tr key={payment.payment_id}>
                  <td>{new Date(payment.payment_date).toLocaleDateString('en-IN')}</td>
                  <td>{payment.site_name}</td>
                  <td><code style={{ fontSize: '0.8rem' }}>{payment.expense_number}</code></td>
                  <td>{payment.supplier_name}</td>
                  <td>{formatINR(payment.amount)}</td>
                  <td>{payment.payment_mode}</td>
                  <td>
                    <Link
                      to={`/admin/sites/${payment.site_id}`}
                      style={{
                        fontSize: 'var(--text-xs)',
                        fontWeight: 'var(--fw-semibold)',
                        color: 'var(--color-primary)',
                        padding: '4px 10px',
                        border: '1px solid var(--color-primary)',
                        borderRadius: 'var(--radius-sm)',
                        whiteSpace: 'nowrap',
                      }}
                    >
                      {t.view}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Pagination page={paymentPage} pages={paymentPages} onPage={setPaymentPage} />
      </section>
    </div>
  );
}
