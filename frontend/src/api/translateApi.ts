import { apiFetch } from './apiClient';

export interface TranslateResult {
  translated: string;
  source: string;
  target: string;
}

export function translateText(text: string, source: 'en' | 'mr', target: 'en' | 'mr'): Promise<TranslateResult> {
  return apiFetch<TranslateResult>('/api/v1/translate', {
    method: 'POST',
    body: JSON.stringify({ text, source, target }),
  });
}

export function translateTextBatch(texts: string[], source: 'en' | 'mr', target: 'en' | 'mr'): Promise<TranslateResult & { translated: string[] }> {
  return apiFetch<TranslateResult & { translated: string[] }>('/api/v1/translate/batch', {
    method: 'POST',
    body: JSON.stringify({ texts, source, target }),
  });
}
