import { useEffect, useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { downloadReport, fetchReport } from '../api/reportApi';
import type { ReportResponse, ReportType } from '../types/reports';
import { listSites } from '../api/siteApi';
import { listSuppliers } from '../api/supplierApi';
import { listCategories } from '../api/categoryApi';
import type { SiteOut, SupplierOut, CategoryOut } from '../types/models';
import './ManagementPage.css';
import './ReportsPage.css';

const REPORT_TYPES: Array<{ value: ReportType; label: string; description: string }> = [
  { value: 'site_expenses', label: 'Site Expenses', description: 'Total expenses, paid and outstanding per site' },
  { value: 'supplier_expenses', label: 'Supplier Expenses', description: 'Expense totals grouped by supplier' },
  { value: 'category_expenses', label: 'Category Expenses', description: 'Expense totals grouped by category' },
  { value: 'monthly_expenses', label: 'Monthly Expenses', description: 'Month-wise expense trend' },
  { value: 'payment_history', label: 'Payment History', description: 'All recorded payments with details' },
  { value: 'custom', label: 'Custom Report', description: 'Choose fields and filters for an administrator report' },
];

const CUSTOM_FIELDS = [
  ['expense_number', 'Expense Number'],
  ['invoice_date', 'Invoice Date'],
  ['created_at', 'Created At'],
  ['site', 'Site'],
  ['supplier', 'Supplier'],
  ['category', 'Category'],
  ['subtotal', 'Subtotal'],
  ['additional_charges', 'Additional Charges'],
  ['total_amount', 'Total Amount'],
  ['paid_amount', 'Paid Amount'],
  ['outstanding', 'Outstanding'],
] as const;

const AMOUNT_KEYS = new Set(['total_amount', 'site_budget', 'paid_total', 'paid_amount', 'total_outstanding', 'outstanding', 'amount']);
const DATE_KEYS = new Set(['payment_date', 'created_at', 'invoice_date']);
const HIDDEN_KEYS = new Set(['reference_number', 'expense_id']);

function formatDisplayValue(key: string, value: unknown): string {
  if (value === null || value === undefined) return '—';
  if (AMOUNT_KEYS.has(key) && (typeof value === 'string' || typeof value === 'number')) {
    const num = Number(value);
    if (!isNaN(num)) {
      return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', minimumFractionDigits: 0, maximumFractionDigits: 0 }).format(num);
    }
  }
  if (DATE_KEYS.has(key) && typeof value === 'string' && value.length >= 10) {
    try {
      return new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    } catch { /* fall through */ }
  }
  if (typeof value === 'object') return JSON.stringify(value);
  return String(value);
}

const HEADER_OVERRIDES: Record<string, string> = {
  site_budget: 'Site Budget',
  paid_total: 'Paid Total',
  paid_amount: 'Paid Amount',
  total_outstanding: 'Total Outstanding',
  payment_id: 'Payment ID',
  expense_number: 'Expense #',
  site_name: 'Site',
  supplier_name: 'Supplier',
  expense_count: 'Expenses',
  total_amount: 'Total Amount',
};

function formatHeader(key: string): string {
  return HEADER_OVERRIDES[key] ?? key.replaceAll('_', ' ').replace(/\b\w/g, (l) => l.toUpperCase());
}

export function ReportsPage() {
  const [reportType, setReportType] = useState<ReportType>('site_expenses');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sites, setSites] = useState<SiteOut[]>([]);
  const [suppliers, setSuppliers] = useState<SupplierOut[]>([]);
  const [categories, setCategories] = useState<CategoryOut[]>([]);
  const [paymentDateFrom, setPaymentDateFrom] = useState('');
  const [paymentDateTo, setPaymentDateTo] = useState('');
  const [customFilterColumn, setCustomFilterColumn] = useState('');
  const [customFilterValue, setCustomFilterValue] = useState('');
  const [customFields, setCustomFields] = useState<string[]>(['expense_number', 'site', 'supplier', 'category', 'total_amount', 'paid_amount', 'outstanding']);

  useEffect(() => {
    void Promise.all([listSites(), listSuppliers(), listCategories()])
      .then(([siteRows, supplierRows, categoryRows]) => {
        setSites(siteRows);
        setSuppliers(supplierRows);
        setCategories(categoryRows);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Unable to load report filters'));
  }, []);

  const filters = {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    site_id: reportType === 'custom' && customFilterColumn === 'site' && customFilterValue ? Number(customFilterValue) : undefined,
    supplier_id: reportType === 'custom' && customFilterColumn === 'supplier' && customFilterValue ? Number(customFilterValue) : undefined,
    category_id: reportType === 'custom' && customFilterColumn === 'category' && customFilterValue ? Number(customFilterValue) : undefined,
    payment_status: reportType === 'custom' && customFilterColumn === 'payment' ? customFilterValue || undefined : undefined,
    payment_date_from: reportType === 'custom' && customFilterColumn === 'date' ? paymentDateFrom || undefined : undefined,
    payment_date_to: reportType === 'custom' && customFilterColumn === 'date' ? paymentDateTo || undefined : undefined,
    fields: reportType === 'custom' ? customFields.join(',') : undefined,
  };

  const selectedType = REPORT_TYPES.find((r) => r.value === reportType);

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchReport(reportType, filters));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate report');
    } finally {
      setLoading(false);
    }
  }

  async function exportReport(format: 'csv' | 'xlsx' | 'pdf') {
    try {
      await downloadReport(reportType, format, filters);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to export report');
    }
  }

  const columns: Column<Record<string, unknown>>[] = report?.data[0]
    ? Object.keys(report.data[0])
        .filter((key) => !HIDDEN_KEYS.has(key))
        .map((key) => ({
          key,
          header: formatHeader(key),
          render: (row) => formatDisplayValue(key, row[key]),
        }))
    : [];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Reports' subtitle='Generate and export operational reports' />
      {error && <ErrorBanner message={error} />}

      <div className='reports-panel'>
        {/* Report type selector */}
        <div className='reports-type-grid'>
          {REPORT_TYPES.map((rt) => (
            <button
              key={rt.value}
              className={`report-type-card ${reportType === rt.value ? 'report-type-card--active' : ''}`}
              onClick={() => { setReportType(rt.value); setReport(null); }}
            >
              <strong>{rt.label}</strong>
              <span>{rt.description}</span>
            </button>
          ))}
        </div>

        {/* Filters row */}
        <div className='reports-filters'>
          <div className='reports-filter-group'>
            <label className='reports-filter-label'>Start Date</label>
            <input type='date' className='reports-filter-input' value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </div>
          <div className='reports-filter-group'>
            <label className='reports-filter-label'>End Date</label>
            <input type='date' className='reports-filter-input' value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </div>
          <Button onClick={() => void generate()} disabled={loading}>
            {loading ? 'Generating...' : 'Generate Report'}
          </Button>
        </div>
        {reportType === 'custom' && (
          <>
            <div className='reports-custom-filter'>
              <div className='reports-filter-group'>
                <label className='reports-filter-label'>Filter column</label>
                <select className='reports-filter-input' value={customFilterColumn} onChange={(e) => { setCustomFilterColumn(e.target.value); setCustomFilterValue(''); }}>
                  <option value=''>No filter</option>
                  <option value='site'>Site</option>
                  <option value='supplier'>Supplier</option>
                  <option value='category'>Category</option>
                  <option value='payment'>Payment</option>
                  <option value='date'>Date</option>
                </select>
              </div>
              {customFilterColumn === 'site' && (
                <div className='reports-filter-group'><label className='reports-filter-label'>Site</label><select className='reports-filter-input' value={customFilterValue} onChange={(e) => setCustomFilterValue(e.target.value)}><option value=''>All sites</option>{sites.map((site) => <option key={site.id} value={site.id}>{site.name}</option>)}</select></div>
              )}
              {customFilterColumn === 'supplier' && (
                <div className='reports-filter-group'><label className='reports-filter-label'>Supplier</label><select className='reports-filter-input' value={customFilterValue} onChange={(e) => setCustomFilterValue(e.target.value)}><option value=''>All suppliers</option>{suppliers.map((supplier) => <option key={supplier.id} value={supplier.id}>{supplier.name}</option>)}</select></div>
              )}
              {customFilterColumn === 'category' && (
                <div className='reports-filter-group'><label className='reports-filter-label'>Category</label><select className='reports-filter-input' value={customFilterValue} onChange={(e) => setCustomFilterValue(e.target.value)}><option value=''>All categories</option>{categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}</select></div>
              )}
              {customFilterColumn === 'payment' && (
                <div className='reports-filter-group'><label className='reports-filter-label'>Payment Status</label><select className='reports-filter-input' value={customFilterValue} onChange={(e) => setCustomFilterValue(e.target.value)}><option value=''>Any status</option><option value='NOT_PAID'>Not paid</option><option value='PARTIALLY_PAID'>Partially paid</option><option value='PAID'>Paid</option></select></div>
              )}
              {customFilterColumn === 'date' && (
                <>
                  <div className='reports-filter-group'><label className='reports-filter-label'>Payment From</label><input type='date' className='reports-filter-input' value={paymentDateFrom} onChange={(e) => setPaymentDateFrom(e.target.value)} /></div>
                  <div className='reports-filter-group'><label className='reports-filter-label'>Payment To</label><input type='date' className='reports-filter-input' value={paymentDateTo} onChange={(e) => setPaymentDateTo(e.target.value)} /></div>
                </>
              )}
            </div>
            <fieldset className='reports-custom-fields'>
              <legend>Custom report columns</legend>
              {CUSTOM_FIELDS.map(([field, label]) => (
                <label key={field}>
                  <input
                    type='checkbox'
                    checked={customFields.includes(field)}
                    onChange={(event) => setCustomFields((current) =>
                      event.target.checked ? [...current, field] : current.filter((item) => item !== field))}
                  />
                  {label}
                </label>
              ))}
            </fieldset>
          </>
        )}
      </div>

      {/* Results */}
      <div className='mgmt-section'>
        <div className='mgmt-section__header'>
          <h3 className='mgmt-section__title'>
            {selectedType?.label ?? 'Report'} Results
            {report ? ` (${report.row_count} rows)` : ''}
          </h3>
          {report && (
            <div style={{ display: 'flex', gap: 'var(--space-2)' }}>
              <Button variant='secondary' size='sm' onClick={() => void exportReport('csv')}>Export CSV</Button>
              <Button variant='secondary' size='sm' onClick={() => void exportReport('xlsx')}>Export XLSX</Button>
              <Button variant='secondary' size='sm' onClick={() => void exportReport('pdf')}>Export PDF</Button>
            </div>
          )}
        </div>
        <DataTable
          columns={columns}
          rows={report?.data ?? []}
          loading={loading}
          rowKey={(row) => String(row.id ?? row.site_id ?? row.supplier_id ?? row.category_id ?? row.expense_id ?? JSON.stringify(row))}
          emptyMessage='Select a report type and click Generate Report.'
        />
      </div>
    </div>
  );
}
