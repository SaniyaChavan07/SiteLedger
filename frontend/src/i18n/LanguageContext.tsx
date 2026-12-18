import { createContext, useContext, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { T } from './translations';

export type Lang = 'en' | 'mr';

interface LangCtx {
  lang: Lang;
  t: (typeof T)['en'] | (typeof T)['mr'];
  toggle: () => void;
}

const LanguageContext = createContext<LangCtx>({
  lang: 'en',
  t: T.en,
  toggle: () => {},
});

const hardcodedMarathi: Record<string, string> = {
  Dashboard: 'डॅशबोर्ड',
  Sites: 'साइट्स',
  Suppliers: 'पुरवठादार',
  Reports: 'अहवाल',
  Categories: 'श्रेणी',
  'Sign out': 'साइन आउट',
  'Search expenses...': 'खर्च शोधा...',
  'Search payments...': 'देयके शोधा...',
  'Recent Expenses': 'अलीकडील खर्च',
  'Recent Payments': 'अलीकडील देयके',
  'Expense #': 'खर्च क्र.',
  Date: 'तारीख',
  Site: 'साइट',
  Supplier: 'पुरवठादार',
  Amount: 'रक्कम',
  Paid: 'भरलेले',
  Method: 'पद्धत',
  View: 'पहा',
  'No expenses found.': 'कोणताही खर्च आढळला नाही.',
  'No payments found.': 'कोणतेही देयक आढळले नाही.',
  'No sites found.': 'कोणतीही साइट आढळली नाही.',
  Active: 'सक्रिय',
  Inactive: 'निष्क्रिय',
  'Budget Utilization': 'बजेट वापर',
  'View Details': 'तपशील पहा',
  'Generate and export operational reports': 'परिचालन अहवाल तयार करा आणि निर्यात करा',
  'Generate Report': 'अहवाल तयार करा',
  'Custom Report': 'सानुकूल अहवाल',
  'Start Date': 'प्रारंभ तारीख',
  'End Date': 'अंतिम तारीख',
  'Custom report columns': 'सानुकूल अहवाल स्तंभ',
};

const originals = new WeakMap<Text, string>();

function textNodes(root: Node = document.body): Text[] {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  let node: Text | null;
  while ((node = walker.nextNode() as Text | null)) {
    const parent = node.parentElement;
    if (parent && !parent.closest('script, style, textarea, input, [contenteditable="true"], .topbar__lang-toggle')) {
      nodes.push(node);
    }
  }
  return nodes;
}

function applyHardcodedLanguage(language: Lang) {
  textNodes().forEach((node) => {
    const text = node.textContent ?? '';
    if (language === 'mr' && hardcodedMarathi[text.trim()] && node.textContent === text) {
      if (!originals.has(node)) originals.set(node, text);
      node.textContent = hardcodedMarathi[text.trim()];
    } else if (language === 'en') {
      const original = originals.get(node);
      if (original !== undefined) node.textContent = original;
    }
  });
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>((localStorage.getItem('siteledger-language') === 'mr' ? 'mr' : 'en'));
  const langRef = useRef(lang);
  langRef.current = lang;

  useEffect(() => {
    if (lang === 'mr') applyHardcodedLanguage('mr');
  }, [lang]);

  useEffect(() => {
    const observer = new MutationObserver(() => {
      if (langRef.current === 'mr') applyHardcodedLanguage('mr');
    });
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    return () => observer.disconnect();
  }, []);

  const toggle = () => {
    const next: Lang = lang === 'en' ? 'mr' : 'en';
    localStorage.setItem('siteledger-language', next);
    langRef.current = next;
    if (next === 'en') applyHardcodedLanguage('en');
    setLang(next);
    if (next === 'mr') requestAnimationFrame(() => applyHardcodedLanguage('mr'));
  };

  return (
  <LanguageContext.Provider value={{ lang, t: T[lang], toggle }}>
      {children}
    </LanguageContext.Provider>
  );
}

// This hook belongs with its provider; Fast Refresh must allow the non-component export.
// eslint-disable-next-line react-refresh/only-export-components
export function useLanguage() {
  return useContext(LanguageContext);
}
