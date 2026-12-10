import { useState } from 'react';
import { Button, DataTable, ErrorBanner, PageHeader } from '../components';
import type { Column } from '../components';
import { downloadReport, fetchReport } from '../api/reportApi';
import type { ReportResponse, ReportType } from '../types/reports';
import { useAuth } from '../auth';
import './ManagementPage.css';
import './ReportsPage.css';

const REPORT_TYPES: Array<{ value: ReportType; label: string }> = [
  { value: 'site_expenses', label: 'Site expenses' },
  { value: 'supplier_expenses', label: 'Supplier expenses' },
  { value: 'category_expenses', label: 'Category expenses' },
  { value: 'monthly_expenses', label: 'Monthly expenses' },
  { value: 'approval_status', label: 'Approval status' },
  { value: 'site_operator_activity', label: 'Site/operator activity' },
];

export function ReportsPage() {
  const { user } = useAuth();
  const [reportType, setReportType] = useState<ReportType>('site_expenses');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const reportTypes = user?.role === 'ADMIN'
    ? [
        ...REPORT_TYPES,
        { value: 'payment_history' as const, label: 'Payment history' },
        { value: 'outstanding_payments' as const, label: 'Outstanding payments' },
      ]
    : REPORT_TYPES;

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      setReport(await fetchReport(reportType, {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to generate report');
    } finally {
      setLoading(false);
    }
  }

  async function exportReport(format: 'csv' | 'xlsx' | 'pdf') {
    try {
      await downloadReport(reportType, format, {
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to export report');
    }
  }

  const columns: Column<Record<string, unknown>>[] = report?.data[0]
    ? Object.keys(report.data[0]).map((key) => ({
        key,
        header: key.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()),
        render: (row) => {
          const value = row[key];
          return typeof value === 'object' ? JSON.stringify(value) : String(value ?? '—');
        },
      }))
    : [];

  return (
    <div className='mgmt-page'>
      <PageHeader title='Reports' subtitle='Generate filtered operational reports and exports' />
      {error && <ErrorBanner message={error} />}
      <div className='mgmt-section reports-toolbar'>
        <label>Report<select value={reportType} onChange={(event) => setReportType(event.target.value as ReportType)}>{reportTypes.map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}</select></label>
        <label>Start date<input type='date' value={startDate} onChange={(event) => setStartDate(event.target.value)} /></label>
        <label>End date<input type='date' value={endDate} onChange={(event) => setEndDate(event.target.value)} /></label>
        <Button onClick={() => void generate()} disabled={loading}>{loading ? 'Generating...' : 'Generate report'}</Button>
        <div className='reports-toolbar__exports'>
          <Button variant='secondary' onClick={() => void exportReport('csv')} disabled={!report}>CSV</Button>
          <Button variant='secondary' onClick={() => void exportReport('xlsx')} disabled={!report}>XLSX</Button>
          <Button variant='secondary' onClick={() => void exportReport('pdf')} disabled={!report}>PDF</Button>
        </div>
      </div>
      <div className='mgmt-section'>
        <div className='mgmt-section__header'><h3 className='mgmt-section__title'>Report results {report ? `(${report.row_count})` : ''}</h3></div>
        <DataTable columns={columns} rows={report?.data ?? []} loading={loading} rowKey={(row) => String(row.id ?? JSON.stringify(row))} emptyMessage='Generate a report to see results.' />
      </div>
    </div>
  );
}
