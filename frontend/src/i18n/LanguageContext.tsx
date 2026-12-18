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
  'records': ' नोंदी',
  'Rows': 'ओळी',
  'Sign out': 'साइन आउट', 
  'Search expenses...': 'खर्च शोधा...',
  'Search suppliers...': 'पुरवठादार शोधा',
  'Search payments...': 'देयके शोधा...',
  'Recent Expenses': 'अलीकडील खर्च',
  'Recent Payments': 'अलीकडील देयके',
  'Search sites...': 'साइट्स शोधा...',
  'All statuses': 'सर्व स्थिती',
  'Sr. No.': 'अनुक्रमांक',
  'Supplier Name':'पुरवठादाराचे नाव',
  'Mobile Number': 'मोबाईल नंबर',
  'GSTIN': 'जीएसटी क्रमांक',
  'Expense #': 'खर्च क्र.',
  'Manage supplier master data': 'पुरवठादाराची माहिती व्यवस्थापित करा',
  'Supplier expenses': '',
  'Payment': 'देयक',
  'Date': 'तारीख',
  'No expenses found.': 'कोणताही खर्च आढळला नाही.',
  'Category': 'विभाग', 
  'Site': 'साइट',
  'Supplier': 'पुरवठादार',
  'Amount': 'रक्कम',
  'Paid': 'भरलेले',
  'Method': 'पद्धत',
  'View': 'पहा',
  'Pay': 'पैसे देणे',
  'Edit Site':'साइट दुरुस्त करा',
  'No payments found.': 'कोणतेही देयक आढळले नाही.',
  'No sites found.': 'कोणतीही साइट आढळली नाही.',
  'Active': 'सक्रिय',
  'Inactive': 'निष्क्रिय',
  'Deactivate': 'निष्क्रिय करा',
  'Delete': 'काढून टाका',
  'Budget Utilization': 'बजेट वापर',
  'Category Name': 'खर्चाच्या श्रेणीचे नाव',
  'Site Expenses': 'साइट खर्च',
  'Manage expense categories and site types': 'खर्चाचे प्रकार आणि साइटचे प्रकार व्यवस्थापित करा',
  'View Details': 'तपशील पहा',
  'Generate and export operational reports': 'परिचालन अहवाल तयार करा आणि डाउनलोड करा',
  'Generate Report': 'अहवाल तयार करा',
  'Custom Report': 'सानुकूल अहवाल',
  'Start Date': 'प्रारंभ दिनांक',
  'End Date': 'अंतिम दिनांक',
  'Custom report columns': 'सानुकूल अहवाल स्तंभ',
  'Site Code':'साइट कोड',
  'Site Type': 'साइट प्रकार',
  'Site Budget': 'साइट बजेट',
  'Invoice': 'बिल',
  'Payments': 'देयके',
   'Status': 'स्थिती',
   'Client / Owner':'क्लायंट/मालक',
   'Client': 'ग्राहक',
   'Address': 'पत्ता',
   'Expected Completion':'अपेक्षित पूर्णता',
   'Description': 'वर्णन',
   'Financial Overview': 'आर्थिक आढावा',
   'Edit Budget': 'बजेट बदला',
    'Total Sites': 'एकूण साइट्स',
    'Total Expenses': 'एकूण खर्च',
    'Total Paid': 'एकूण भरलेले',
    'outstanding': 'बाकी रक्कम',
    'recent Expenses': 'अलीकडील खर्च',
    'recent Payments': 'अलीकडील देयके',
    'search Expenses': 'खर्च शोधा...',
    'search Payments': 'देयके शोधा...',
    'expense No': 'खर्च क्र.',
    'date': 'तारीख',
    'site': 'साइट',
    'supplier': 'पुरवठादार',
    'amount': 'रक्कम',
    'paid': 'भरलेले',
    'method': 'पद्धत',
    'view': 'पहा',
    'no Expenses': 'कोणताही खर्च आढळला नाही.',
    'no Payments': 'कोणतेही देयक आढळले नाही.',
    'no Sites': 'कोणतीही साइट आढळली नाही.',
    'total Expenses': 'एकूण खर्च',
    'total Paid': 'एकूण भरलेले',
    'Outstanding': 'बाकी रक्कम',
    'budget Utilization': 'बजेट वापर',
    'spent': 'खर्च',
    'Budget': 'बजेट',
    'no Budget': 'बजेट सेट नाही',
    'over Budget By': 'बजेटपेक्षा जास्त',
    'view Details': 'तपशील पहा',
    'page': 'पृष्ठ',
    'of': 'पैकी',
    'Previous': '← मागे',
    'Next': 'पुढे →',
    'First': 'पहिले',
    'Last': 'शेवटचे',
    'Manage construction sites': 'बांधकाम साइट व्यवस्थापित करा',
    'over Budget Warning': 'बजेटपेक्षा जास्त आहे',
    'dismiss': 'बंद करा',
    'nav Dashboard': 'डॅशबोर्ड',
    'nav Sites': 'साइट्स',
    'nav Suppliers': 'पुरवठादार',
    'nav Reports': 'अहवाल',
    'nav Categories': 'श्रेणी',
    'sign Out': 'साइन आउट',
    'site Code': 'साइट कोड',
    'site Type': 'साइट प्रकार',
    'Code': 'कोड',
    'Name': 'साइटचे नाव',
    'Type': 'प्रकार',
    'Created': 'तयार केले',
    'Actions': 'कृती',
    
    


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
