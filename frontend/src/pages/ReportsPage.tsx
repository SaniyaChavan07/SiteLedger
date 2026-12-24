import { useEffect, useState } from 'react';
import { Button, ErrorBanner, PageHeader, Spinner } from '../components';
import { fetchV2Report, downloadV2Report } from '../api/reportApi';
import type { V2ReportType, V2ReportResponse } from '../types/reports';
import { listSites } from '../api/siteApi';
import { listSuppliers } from '../api/supplierApi';
import { listCategories } from '../api/categoryApi';
import type { SiteOut, SupplierOut, CategoryOut } from '../types/models';
import './ManagementPage.css';
import './ReportsPage.css';

const V2_REPORT_TYPES: Array<{ value: V2ReportType; label: string; description: string }> = [
  { value: 'expense_wise', label: 'Expense-wise Report', description: 'Every expense with paid and outstanding amounts' },
  { value: 'site_wise', label: 'Site-wise Report', description: 'Budget vs expense per construction site' },
  { value: 'site_detail', label: 'Site Detail Report', description: 'Full site info, financial summary, expenses and payments for one site' },
  { value: 'supplier_wise', label: 'Supplier-wise Report', description: 'Expenses grouped by site and supplier' },
  { value: 'general_financial', label: 'General Financial Report', description: 'Monthly expense and payment trend with running outstanding' },
  { value: 'payment_history_v2', label: 'Payment History Report', description: 'Every payment transaction with site and supplier details' },
];

const MONEY_KEYS = new Set([
  'total_expense', 'paid_expense', 'outstanding_amount',
  'total_budget', 'remaining_budget', 'over_budget_by',
  'total_expense_amount', 'paid_expenses', 'paid_amount',
  'monthly_expenses', 'monthly_payments', 'net_change_in_outstanding',
  'closing_outstanding', 'payment_amount', 'opening_outstanding',
  'total_expenses_during_period', 'total_payments_during_period',
  'net_change_in_outstanding', 'total_expense', 'total_paid_expense',
  'total_outstanding', 'total_paid_amount', 'total_outstanding_amount',
  'total_payment_amount',
]);

const SKIP_KEYS = new Set(['_row_type', '_site_id']);

const HEADER_LABELS: Record<string, string> = {
  sr_no: 'Sr. No.', exp_id: 'Exp_ID', exp_date: 'Exp_Date',
  site_name: 'Site Name (Site ID)', paid_to: 'Paid To (Supplier)',
  category: 'Category', total_expense: 'Total Expense',
  paid_expense: 'Paid Expense', outstanding_amount: 'Outstanding Amount',
  site_created_date: 'Site Created Date', address: 'Address',
  total_budget: 'Total Budget', remaining_budget: 'Remaining Budget',
  over_budget_by: 'Over Budget By', total_expense_amount: 'Total Expense Amount',
  paid_expenses: 'Paid Expenses', site_status: 'Site Status',
  supplier_name: 'Supplier Name', expense_category: 'Expense Category',
  paid_amount: 'Paid Amount', month: 'Month',
  expense_count: 'Expense Count', monthly_expenses: 'Monthly Expenses',
  payment_count: 'Payment Count', monthly_payments: 'Monthly Payments',
  net_change_in_outstanding: 'Net Change', closing_outstanding: 'Closing Outstanding',
  payment_id: 'Payment ID', payment_date: 'Payment Date',
  expense_id: 'Expense ID', payment_method: 'Payment Method',
  payment_amount: 'Payment Amount',
};

function fmtMoney(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—';
  if (value === 'Budget Not Set') return 'Budget Not Set';
  const n = Number(value);
  if (isNaN(n)) return String(value);
  return new Intl.NumberFormat('en-IN', {
    style: 'currency', currency: 'INR',
    minimumFractionDigits: 2, maximumFractionDigits: 2,
  }).format(n);
}

function fmtCell(key: string, value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (MONEY_KEYS.has(key)) return fmtMoney(value);
  return String(value);
}

function SummaryTable({ summary, heading }: { summary: Record<string, unknown>; heading?: string }) {
  const entries = Object.entries(summary);
  // Pair entries into rows of 2
  const rows: Array<[string, unknown, string?, unknown?]> = [];
  for (let i = 0; i < entries.length; i += 2) {
    rows.push([entries[i][0], entries[i][1], entries[i + 1]?.[0], entries[i + 1]?.[1]]);
  }
  return (
    <div className='reports-summary-wrap'>
      <p className='reports-summary-heading'>{heading ?? 'Financial Summary'}</p>
      <table className='reports-summary-table'>
        <tbody>
          {rows.map(([k1, v1, k2, v2], i) => (
            <tr key={i}>
              <td>{k1.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</td>
              <td>{MONEY_KEYS.has(k1) ? fmtMoney(v1) : String(v1 ?? '—')}</td>
              {k2 !== undefined ? (
                <>
                  <td>{k2.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</td>
                  <td>{MONEY_KEYS.has(k2) ? fmtMoney(v2) : String(v2 ?? '—')}</td>
                </>
              ) : (<><td /><td /></>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ReportsPage() {
  const [reportType, setReportType] = useState<V2ReportType>('expense_wise');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [siteId, setSiteId] = useState('');
  const [supplierId, setSupplierId] = useState('');
  const [categoryId, setCategoryId] = useState('');
  const [report, setReport] = useState<V2ReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState<'pdf' | 'xlsx' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);

  useEffect(() => {
    void Promise.all([listSites(), listSuppliers(), listCategories()])
      .then(([s, sup, cat]) => { setSites(s); setSuppliers(sup); setCategories(cat); })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load filters'));
  }, []);

  const isSiteOnly = reportType === 'site_wise' || reportType === 'site_detail';
  const showSupplier = !isSiteOnly;
  const showCategory = !isSiteOnly && reportType !== 'payment_history_v2';
  // site_detail requires a site to be selected
  const requireSite = reportType === 'site_detail';

  const filters = {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    site_id: siteId ? Number(siteId) : undefined,
    supplier_id: showSupplier && supplierId ? Number(supplierId) : undefined,
    category_id: showCategory && categoryId ? Number(categoryId) : undefined,
  };

  async function generate() {
    if (requireSite && !siteId) {
      setError('Please select a site to generate this report.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchV2Report(reportType, filters));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate report');
    } finally {
      setLoading(false);
    }
  }

  async function exportReport(format: 'pdf' | 'xlsx') {
    setExporting(format);
    setError(null);
    try {
      await downloadV2Report(reportType, format, filters);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to export report');
    } finally {
      setExporting(null);
    }
  }

  const rows = report?.rows ?? [];
  const columns = rows.length > 0
    ? Object.keys(rows[0]).filter(k => !SKIP_KEYS.has(k))
    : [];

  const selectedType = V2_REPORT_TYPES.find(r => r.value === reportType);
  // For site_wise/site_detail with a specific site selected, get the site name
  const selectedSite = siteId ? sites.find(s => String(s.id) === siteId) : null;

  return (
    <div className='mgmt-page'>
      <PageHeader title='Reports' subtitle='Generate and export financial reports for Shree Jay Ganesh Enterprises' />
      {error && <ErrorBanner message={error} />}

      <div className='reports-panel'>
        {/* Report type selector */}
        <div className='reports-type-grid'>
          {V2_REPORT_TYPES.map((rt) => (
            <button
              key={rt.value}
              className={`report-type-card ${reportType === rt.value ? 'report-type-card--active' : ''}`}
              onClick={() => { setReportType(rt.value); setReport(null); setError(null); }}
            >
              <strong>{rt.label}</strong>
              <span>{rt.description}</span>
            </button>
          ))}
        </div>

        {/* Filters */}
        <div className='reports-filters'>
          <div className='reports-filter-group'>
            <label className='reports-filter-label'>Start Date</label>
            <input type='date' className='reports-filter-input' value={startDate} onChange={e => setStartDate(e.target.value)} />
          </div>
          <div className='reports-filter-group'>
            <label className='reports-filter-label'>End Date</label>
            <input type='date' className='reports-filter-input' value={endDate} onChange={e => setEndDate(e.target.value)} />
          </div>
          <div className='reports-filter-group'>
            <label className='reports-filter-label'>Site{requireSite ? ' *' : ''}</label>
            <select className='reports-filter-input' value={siteId} onChange={e => setSiteId(e.target.value)}>
              {!requireSite && <option value=''>All Sites</option>}
              {requireSite && <option value=''>— Select a site —</option>}
              {sites.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          {showSupplier && (
            <div className='reports-filter-group'>
              <label className='reports-filter-label'>Supplier</label>
              <select className='reports-filter-input' value={supplierId} onChange={e => setSupplierId(e.target.value)}>
                <option value=''>All Suppliers</option>
                {suppliers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
          )}
          {showCategory && (
            <div className='reports-filter-group'>
              <label className='reports-filter-label'>Category</label>
              <select className='reports-filter-input' value={categoryId} onChange={e => setCategoryId(e.target.value)}>
                <option value=''>All Categories</option>
                {categories.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
          )}
          <Button onClick={() => void generate()} disabled={loading}>
            {loading ? 'Generating…' : 'Generate Report'}
          </Button>
        </div>
      </div>

      {/* Results */}
      {loading && <div style={{ padding: 'var(--space-8)', textAlign: 'center' }}><Spinner /></div>}

      {report && !loading && (
        <div className='mgmt-section'>
          <div className='mgmt-section__header'>
            <h3 className='mgmt-section__title'>
              {selectedType?.label} — {rows.length} row{rows.length !== 1 ? 's' : ''}
            </h3>
            <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
              <Button variant='secondary' size='sm' disabled={exporting === 'pdf'} onClick={() => void exportReport('pdf')}>
                {exporting === 'pdf' ? 'Exporting…' : 'Export PDF'}
              </Button>
              <Button variant='secondary' size='sm' disabled={exporting === 'xlsx'} onClick={() => void exportReport('xlsx')}>
                {exporting === 'xlsx' ? 'Exporting…' : 'Export XLSX'}
              </Button>
            </div>
          </div>

          {/* Summary table */}
          {report.summary && Object.keys(report.summary).length > 0 && (
            <SummaryTable summary={report.summary as Record<string, unknown>} />
          )}

          {/* Site name heading for site_wise/site_detail with a specific site */}
          {(reportType === 'site_wise' || reportType === 'site_detail') && selectedSite && (
            <div className='reports-site-heading'>{selectedSite.name} ({selectedSite.site_code})</div>
          )}

          {/* Site detail: multi-section render */}
          {reportType === 'site_detail' && report.site_info && (
            <SiteDetailSections report={report} />
          )}

          {/* Standard data table (not site_detail) */}
          {reportType !== 'site_detail' && (
            rows.length === 0 ? (
              <p className='reports-empty'>No records match the selected filters.</p>
            ) : (
              <ReportDataTable
                rows={rows}
                columns={columns.filter(col =>
                  // hide site_name column when a specific site is selected for site_wise
                  !(reportType === 'site_wise' && selectedSite && col === 'site_name')
                )}
                grandTotal={(report.grand_total ?? report.totals) as Record<string, unknown> | undefined}
              />
            )
          )}
        </div>
      )}
    </div>
  );
}

// ── Reusable data table ───────────────────────────────────────────────────────

function ReportDataTable({
  rows, columns, grandTotal,
}: {
  rows: Record<string, unknown>[];
  columns: string[];
  grandTotal?: Record<string, unknown>;
}) {
  return (
    <div className='reports-table-wrap'>
      <table className='reports-table'>
        <thead>
          <tr>
            {columns.map(col => (
              <th key={col} className={MONEY_KEYS.has(col) ? 'reports-th--right' : ''}>
                {HEADER_LABELS[col] ?? col.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const rowType = row['_row_type'] as string | undefined;
            const cls = rowType === 'subtotal'
              ? 'reports-tr--subtotal'
              : rowType === 'grand_total'
              ? 'reports-tr--grand-total'
              : i % 2 === 1 ? 'reports-tr--alt' : '';
            return (
              <tr key={i} className={cls}>
                {columns.map(col => (
                  <td key={col} className={MONEY_KEYS.has(col) ? 'reports-td--right' : ''}>
                    {fmtCell(col, row[col])}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
        {grandTotal && (
          <tfoot>
            <tr className='reports-tr--grand-total'>
              {columns.map((col, ci) => (
                <td key={col} className={MONEY_KEYS.has(col) ? 'reports-td--right' : ''}>
                  {ci === 0 ? 'GRAND TOTAL' : fmtCell(col, grandTotal[col])}
                </td>
              ))}
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

// ── Site detail multi-section renderer ────────────────────────────────────────

const SITE_INFO_LABELS: Record<string, string> = {
  site_code: 'Site Code', site_type: 'Site Type', status: 'Status',
  client_name: 'Client / Owner', address: 'Address', city: 'City',
  state: 'State', pin_code: 'PIN Code', start_date: 'Start Date',
  expected_completion_date: 'Expected Completion', description: 'Description',
};

const SITE_FINANCIAL_MONEY = new Set([
  'budget', 'total_expenses', 'total_paid', 'outstanding',
  'remaining_budget', 'over_budget_amount',
]);

const EXPENSE_COLS = ['sr_no', 'exp_id', 'exp_date', 'paid_to', 'category', 'total_expense', 'paid_expense', 'outstanding_amount'];
const PAYMENT_COLS = ['sr_no', 'payment_id', 'payment_date', 'expense_id', 'payment_method', 'payment_amount'];

function SiteDetailSections({ report }: { report: V2ReportResponse }) {
  const info = report.site_info as Record<string, unknown> | undefined;
  const financial = report.financial_summary as Record<string, unknown> | undefined;
  const expenses = (report.expenses ?? []) as Record<string, unknown>[];
  const payments = (report.payments ?? []) as Record<string, unknown>[];

  return (
    <>
      {/* Site Information */}
      {info && (
        <>
          <p className='reports-section-label'>Site Information</p>
          <div className='reports-summary-wrap' style={{ marginTop: 0 }}>
            <table className='reports-summary-table'>
              <tbody>
                {Object.entries(info).map(([k, v], i, arr) => {
                  if (i % 2 !== 0) return null;
                  const [k2, v2] = arr[i + 1] ?? [];
                  return (
                    <tr key={k}>
                      <td>{SITE_INFO_LABELS[k] ?? k.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</td>
                      <td>{String(v ?? '—')}</td>
                      {k2 ? (
                        <>
                          <td>{SITE_INFO_LABELS[k2] ?? k2.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}</td>
                          <td>{String(v2 ?? '—')}</td>
                        </>
                      ) : <><td /><td /></>}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {/* Financial Summary */}
      {financial && (
        <SummaryTable summary={financial} heading='Financial Summary' />
      )}

      {/* Expenses */}
      <p className='reports-section-label'>Expenses ({expenses.length})</p>
      {expenses.length === 0 ? (
        <p className='reports-empty'>No expenses recorded.</p>
      ) : (
        <ReportDataTable
          rows={expenses}
          columns={EXPENSE_COLS}
          grandTotal={report.expense_grand_total as Record<string, unknown> | undefined}
        />
      )}

      {/* Payments */}
      <p className='reports-section-label'>Payments ({payments.length})</p>
      {payments.length === 0 ? (
        <p className='reports-empty'>No payments recorded.</p>
      ) : (
        <ReportDataTable
          rows={payments}
          columns={PAYMENT_COLS}
          grandTotal={report.payment_grand_total as Record<string, unknown> | undefined}
        />
      )}
    </>
  );
}
