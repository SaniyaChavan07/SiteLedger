import { apiFetch, getToken } from './apiClient';
import { queryString } from './query';
import type { ReportType, V2ReportResponse, V2ReportType } from '../types/reports';

type ReportResponse = Record<string, unknown>;

export type ReportFilters = Record<string, string | number | undefined>;

export function fetchReport(type: ReportType, filters: ReportFilters): Promise<ReportResponse> { // eslint-disable-line @typescript-eslint/no-explicit-any
  return apiFetch(`/api/v1/reports/${type}${queryString(filters)}`);
}

export function fetchV2Report(type: V2ReportType, filters: ReportFilters): Promise<V2ReportResponse> {
  return apiFetch(`/api/v1/reports/v2/${type}${queryString(filters)}`);
}

export async function downloadReport(type: ReportType, format: 'csv' | 'xlsx' | 'pdf', filters: ReportFilters): Promise<void> {
  const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  const token = getToken();
  const response = await fetch(`${API_BASE}/api/v1/reports/${type}/export${queryString({ ...filters, format })}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new Error('Unable to download report');
  const blob = await response.blob();
  const disposition = response.headers.get('content-disposition') ?? '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = match?.[1] ?? `${type}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export async function downloadV2Report(type: V2ReportType, format: 'xlsx' | 'pdf', filters: ReportFilters): Promise<void> {
  const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000';
  const token = getToken();
  const response = await fetch(`${API_BASE}/api/v1/reports/v2/${type}/export${queryString({ ...filters, format })}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new Error('Unable to download report');
  const blob = await response.blob();
  const disposition = response.headers.get('content-disposition') ?? '';
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = match?.[1] ?? `${type}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
