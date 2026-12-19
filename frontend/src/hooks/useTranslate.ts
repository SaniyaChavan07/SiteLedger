import { useState } from 'react';
import { translateText } from '../api/translateApi';
import { useLanguage } from '../i18n/LanguageContext';

export function useTranslate() {
  const { lang } = useLanguage();
  const [translating, setTranslating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function translate(text: string): Promise<string> {
    if (!text.trim()) return text;
    const source = lang === 'en' ? 'en' : 'mr';
    const target = lang === 'en' ? 'mr' : 'en';
    setTranslating(true);
    setError(null);
    try {
      const result = await translateText(text, source, target);
      return result.translated;
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Translation failed';
      setError(msg);
      return text;
    } finally {
      setTranslating(false);
    }
  }

  return { translate, translating, error };
}
