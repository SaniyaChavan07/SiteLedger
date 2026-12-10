/**
 * OperatorSiteDetailPage — Operator view of a single assigned site.
 *
 * Sections:
 *   A. Overview — site name, type, address, budget, status.
 *   B. My Expenses — own expenses for this site, with status filter.
 *   C. Activity — timeline derived from own expenses for this site.
 *
 * Data sources:
 *   - GET /api/v1/sites/:siteId        → site details (403 if not assigned)
 *   - GET /api/v1/expenses             → all own expenses; filtered by site_id client-side
 *
 * Payment fields are intentionally absent from OperatorExpenseOut.
 * The backend enforces this via separate response schemas.
 *
 * Activity timeline is derived from own expenses:
 *   - Expense created (created_at)
 *   - Expense submitted (submitted_at)
 *   - Status transitions from approval_status (RETURNED / APPROVED / REJECTED)
 * No fabricated events. No admin-only approval event log is used here.
 */

import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Button,
  DataTable,
  ErrorBanner,
  PageHeader,
  Pagination,
  Spinner,
  StatusBadge,
} from '../../components';
import type { Column } from '../../components';
import type { ExpenseStatus } from '../../components';
import { getSite, listSiteExpenses } from '../../api/siteApi';
import type { SiteOut } from '../../types/models';
import { formatDate, formatINR, siteTypeName } from '../../types/models';
import type { OperatorExpenseOut } from '../../types/expenses';
import { EXPENSE_STATUS_OPTIONS } from '../expenses/expenseStatusOptions';
import '../ManagementPage.css';
import '../expenses/ExpenseDetailPage.css';
import './OperatorSiteDetailPage.css';

type TabId = 'overview' | 'expenses' | 'activity';

// ── Activity event helpers ────────────────────────────────────────────────────

interface ActivityEvent {
  id: string;
  date: string;      // ISO string for sorting
  label: string;
  detail: string | null;
  kind: 'created' | 'submitted' | 'returned' | 'approved' | 'rejected';
  expenseNumber: string;
  expenseId: number;
}

function buildActivity(expenses: OperatorExpenseOut[]): ActivityEvent[] {
  const events: ActivityEvent[] = [];

  for (const exp of expenses) {
    // Created
    events.push({
      id: `${exp.id}-created`,
      date: exp.created_at,
      label: 'Expense created',
      detail: exp.notes ?? null,
      kind: 'created',
      expenseNumber: exp.expense_number,
      expenseId: exp.id,
    });

    // Submitted
    if (exp.submitted_at) {
      events.push({
        id: `${exp.id}-submitted`,
        date: exp.submitted_at,
        label: 'Expense submitted for approval',
        detail: null,
        kind: 'submitted',
        expenseNumber: exp.expense_number,
        expenseId: exp.id,
      });
    }

    // Terminal / current status events
    if (exp.approval_status === 'APPROVED') {
      events.push({
        id: `${exp.id}-approved`,
        date: exp.updated_at,
        label: 'Expense approved',
        detail: null,
        kind: 'approved',
        expenseNumber: exp.expense_number,
        expenseId: exp.id,
      });
    }
    if (exp.approval_status === 'RETURNED') {
      events.push({
        id: `${exp.id}-returned`,
        date: exp.updated_at,
        label: 'Expense returned for correction',
        detail: null,
        kind: 'returned',
        expenseNumber: exp.expense_number,
        expenseId: exp.id,
      });
    }
    if (exp.approval_status === 'REJECTED') {
      events.push({
        id: `${exp.id}-rejected`,
        date: exp.updated_at,
        label: 'Expense rejected',
        detail: null,
        kind: 'rejected',
        expenseNumber: exp.expense_number,
        expenseId: exp.id,
      });
    }
  }

  // Sort descending so most recent is first
  events.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
  return events;
}

const KIND_COLOR: Record<ActivityEvent['kind'], string> = {
  created:     'var(--color-draft)',
  submitted:   'var(--color-submitted)',
  returned:    'var(--color-returned)',
  approved:    'var(--color-approved)',
  rejected:    'var(--color-rejected)',
};
const KIND_DOT: Record<ActivityEvent['kind'], string> = {
  created:     'var(--color-draft-bg)',
  submitted:   'var(--color-submitted-bg)',
  returned:    'var(--color-returned-bg)',
  approved:    'var(--color-approved-bg)',
  rejected:    'var(--color-rejected-bg)',
};

// ── Page component ────────────────────────────────────────────────────────────

export function OperatorSiteDetailPage() {
  const { siteId } = useParams<{ siteId: string }>();
  const navigate = useNavigate();
  const numericId = Number(siteId);
  const validSiteId = Number.isSafeInteger(numericId) && numericId > 0;

  const [site, setSite] = useState<SiteOut | null>(null);
  const [siteExpenses, setSiteExpenses] = useState<OperatorExpenseOut[]>([]);
  const [expensePage, setExpensePage] = useState(1);
  const [expensePageSize, setExpensePageSize] = useState(10);
  const [expenseResult, setExpenseResult] = useState<{
    total: number;
    page: number;
    page_size: number;
    total_pages: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadedSiteId, setLoadedSiteId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const loadRequestId = useRef(0);
  const [activeTab, setActiveTab] = useState<TabId>('overview');
  const [statusFilter, setStatusFilter] = useState('');

  const fetchSiteData = useCallback(
    () => Promise.all([
      getSite(numericId),
      listSiteExpenses<OperatorExpenseOut>(numericId, { page: expensePage, page_size: expensePageSize }),
    ]),
    [expensePage, expensePageSize, numericId]
  );

  const applySiteData = useCallback(
    ([siteData, expenseData]: Awaited<ReturnType<typeof fetchSiteData>>) => {
      setSite(siteData);
      setSiteExpenses(expenseData.items);
      setExpenseResult({
        total: expenseData.total,
        page: expenseData.page,
        page_size: expenseData.page_size,
        total_pages: expenseData.total_pages,
      });
      setError(null);
      setLoading(false);
      setLoadedSiteId(numericId);
    },
    [numericId]
  );

  const loadAll = useCallback(async () => {
    if (!validSiteId) return;
    const requestId = ++loadRequestId.current;
    setLoading(true);
    setError(null);
    try {
      // Both calls run in parallel. getSite returns 403 if not assigned.
      const data = await fetchSiteData();
      if (requestId === loadRequestId.current) applySiteData(data);
    } catch (err) {
      if (requestId === loadRequestId.current) {
        setError(err instanceof Error ? err.message : 'Failed to load site');
        setLoading(false);
        setLoadedSiteId(numericId);
      }
    }
  }, [applySiteData, fetchSiteData, numericId, validSiteId]);

  useEffect(() => {
    if (!validSiteId) return;
    const requestId = ++loadRequestId.current;
    fetchSiteData()
      .then((data) => {
        if (requestId === loadRequestId.current) applySiteData(data);
      })
      .catch((err: unknown) => {
        if (requestId === loadRequestId.current) {
          setError(err instanceof Error ? err.message : 'Failed to load site');
          setLoading(false);
          setLoadedSiteId(numericId);
        }
      });
    return () => { loadRequestId.current += 1; };
  }, [applySiteData, fetchSiteData, numericId, validSiteId]);

  if (!validSiteId) {
    return (
      <div className='mgmt-page'>
        <Link to='/operator/my-sites' className='breadcrumb-link'>← My Sites</Link>
        <ErrorBanner message='Invalid site ID.' />
      </div>
    );
  }

  if (loading || loadedSiteId !== numericId) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}>
        <Spinner size={40} />
      </div>
    );
  }

  if (error && !site) {
    return (
      <div className='mgmt-page'>
        <div style={{ marginBottom: 'var(--space-4)' }}>
          <Link to='/operator/my-sites' className='breadcrumb-link'>← My Sites</Link>
        </div>
        <ErrorBanner message={error} onRetry={loadAll} />
      </div>
    );
  }

  if (!site) return null;

  const filteredExpenses = statusFilter
    ? siteExpenses.filter((e) => e.approval_status === statusFilter)
    : siteExpenses;

  const activityEvents = buildActivity(siteExpenses);

  const expenseColumns: Column<OperatorExpenseOut>[] = [
    {
      key: 'num',
      header: 'Expense #',
      render: (r) => (
        <code style={{ fontSize: 'var(--text-xs)', fontFamily: 'var(--font-mono)' }}>
          {r.expense_number}
        </code>
      ),
    },
    {
      key: 'date',
      header: 'Invoice Date',
      render: (r) => (r.invoice_date ? formatDate(r.invoice_date) : '—'),
    },
    {
      key: 'notes',
      header: 'Description',
      render: (r) => (
        <span style={{ color: 'var(--color-text-secondary)', fontSize: 'var(--text-sm)' }}>
          {r.notes ? (r.notes.length > 55 ? r.notes.slice(0, 55) + '…' : r.notes) : '—'}
        </span>
      ),
    },
    {
      key: 'total',
      header: 'Total',
      render: (r) => (
        <strong style={{ color: 'var(--color-primary)' }}>{formatINR(r.total_amount)}</strong>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => <StatusBadge status={r.approval_status as ExpenseStatus} />,
    },
    {
      key: 'created',
      header: 'Created',
      render: (r) => formatDate(r.created_at),
    },
  ];

  return (
    <div className='mgmt-page'>
      {/* Breadcrumb */}
      <div className='op-site-breadcrumb'>
        <Link to='/operator/my-sites' className='breadcrumb-link'>← My Sites</Link>
      </div>

      <PageHeader
        title={site.name}
        subtitle={site.site_code + (site.address ? ' · ' + site.address : '')}
        actions={
          <Button variant='secondary' size='sm' onClick={loadAll}>↻ Refresh</Button>
        }
      />
      {expenseResult && <Pagination page={expenseResult.page} pageSize={expenseResult.page_size} total={expenseResult.total} totalPages={expenseResult.total_pages} onPageChange={setExpensePage} onPageSizeChange={(size) => { setExpensePageSize(size); setExpensePage(1); }} />}

      {error && <ErrorBanner message={error} />}

      {/* Tab bar */}
      <div className='op-site-tabs' role='tablist'>
        {(['overview', 'expenses', 'activity'] as TabId[]).map((tab) => (
          <button
            key={tab}
            role='tab'
            aria-selected={activeTab === tab}
            className={'op-site-tab' + (activeTab === tab ? ' op-site-tab--active' : '')}
            onClick={() => setActiveTab(tab)}
          >
            {tab === 'overview' ? 'Overview'
              : tab === 'expenses' ? `My Expenses (${siteExpenses.length})`
              : `Activity (${activityEvents.length})`}
          </button>
        ))}
      </div>

      {/* ── A. Overview ─────────────────────────────────────────────────── */}
      {activeTab === 'overview' && (
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>Site Overview</span>
            <span className={'badge ' + (site.is_active ? 'badge--active' : 'badge--inactive')}>
              {site.is_active ? 'Active' : 'Inactive'}
            </span>
          </div>
          <div className='detail-section__body'>
            <div className='expense-detail__meta-grid'>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site Code</span>
                <span className='expense-detail__meta-value'>
                  <code style={{ fontFamily: 'var(--font-mono)' }}>{site.site_code}</code>
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site Name</span>
                <span className='expense-detail__meta-value'>{site.name}</span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site Type</span>
                <span className='expense-detail__meta-value'>{siteTypeName(site.site_type_id)}</span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Address</span>
                <span className='expense-detail__meta-value'>{site.address ?? '—'}</span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Approved Budget</span>
                <span className='expense-detail__meta-value' style={{ color: 'var(--color-primary)', fontWeight: 700 }}>
                  {formatINR(site.budget)}
                </span>
              </div>
              <div className='expense-detail__meta-item'>
                <span className='expense-detail__meta-label'>Site Created</span>
                <span className='expense-detail__meta-value'>{formatDate(site.created_at)}</span>
              </div>
            </div>

            {/* Quick expense summary */}
            <div className='op-site-summary' style={{ marginTop: 'var(--space-6)' }}>
              <p className='op-site-summary__heading'>Your Expense Summary for this Site</p>
              <div className='op-site-summary__grid'>
                {(['DRAFT', 'SUBMITTED', 'RETURNED', 'APPROVED', 'REJECTED'] as const).map((s) => {
                  const count = siteExpenses.filter((e) => e.approval_status === s).length;
                  return (
                    <button
                      key={s}
                      className='op-site-summary__pill'
                      onClick={() => { setActiveTab('expenses'); setStatusFilter(s); }}
                      type='button'
                      title={`Show ${s.toLowerCase()} expenses`}
                    >
                      <span className={'status-badge status-badge--' + s.toLowerCase()}>
                        {s.charAt(0) + s.slice(1).toLowerCase()}
                      </span>
                      <span className='op-site-summary__count'>{count}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ── B. My Expenses ──────────────────────────────────────────────── */}
      {activeTab === 'expenses' && (
        <div className='mgmt-section'>
          <div className='mgmt-section__header'>
            <h3 className='mgmt-section__title'>
              My Expenses {!loading && `(${filteredExpenses.length})`}
            </h3>
            <div style={{ display: 'flex', gap: 'var(--space-3)', alignItems: 'center', flexWrap: 'wrap' }}>
              <select
                className='form-select'
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                style={{ width: 'auto', minWidth: 150 }}
                aria-label='Filter by status'
              >
                {EXPENSE_STATUS_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
              <Button
                size='sm'
                onClick={() => navigate(`/operator/my-expenses/new`)}
              >
                + New Expense
              </Button>
            </div>
          </div>
          <DataTable
            columns={expenseColumns}
            rows={filteredExpenses}
            loading={false}
            rowKey={(r) => r.id}
            onRowClick={(r) => navigate('/operator/my-expenses/' + r.id)}
            emptyMessage={
              statusFilter
                ? `No ${statusFilter.toLowerCase()} expenses for this site.`
                : 'No expenses for this site yet.'
            }
          />
        </div>
      )}

      {/* ── C. Activity ─────────────────────────────────────────────────── */}
      {activeTab === 'activity' && (
        <div className='detail-section'>
          <div className='detail-section__header'>
            <span className='detail-section__title'>Activity Timeline</span>
            <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
              Based on your expenses for this site
            </span>
          </div>
          <div className='detail-section__body'>
            {activityEvents.length === 0 ? (
              <p style={{ color: 'var(--color-text-muted)', fontSize: 'var(--text-sm)' }}>
                No activity yet. Create an expense to get started.
              </p>
            ) : (
              <ol className='activity-timeline' aria-label='Site activity timeline'>
                {activityEvents.map((ev) => (
                  <li key={ev.id} className='activity-event'>
                    <div
                      className='activity-event__dot'
                      style={{ background: KIND_DOT[ev.kind], borderColor: KIND_COLOR[ev.kind] }}
                      aria-hidden='true'
                    />
                    <div className='activity-event__body'>
                      <div className='activity-event__header'>
                        <span
                          className='activity-event__label'
                          style={{ color: KIND_COLOR[ev.kind] }}
                        >
                          {ev.label}
                        </span>
                        <time
                          className='activity-event__time'
                          dateTime={ev.date}
                        >
                          {formatDate(ev.date)}
                        </time>
                      </div>
                      <button
                        className='activity-event__expense-link'
                        onClick={() => navigate('/operator/my-expenses/' + ev.expenseId)}
                        type='button'
                      >
                        {ev.expenseNumber}
                      </button>
                      {ev.detail && (
                        <p className='activity-event__detail'>{ev.detail}</p>
                      )}
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
