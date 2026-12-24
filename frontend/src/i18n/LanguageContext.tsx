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
  'Shree Jay Ganesh Enterprises': 'श्री जय गणेश एंटरप्रायझेस',
  'Select a report type and click Generate Report.': 'रिपोर्टचा प्रकार निवडा आणि \'अहवाल तयार करा\' वर क्लिक करा.',
  'Over Budget By': 'बजेटपेक्षा जास्त रक्कम',
  'Expense Date': 'खर्च दिनांक',
  'Invoice Number': 'बिल क्रमांक',
  'Expense Category':'खर्चाचे प्रकार',
  'Expenses': 'खर्च',
  'Paid Total': 'एकूण भरलेली रक्कम',
  'Site Id': 'साइट क्रमांक',
  'Supplier Id': 'पुरवठादार क्रमांक',
  'Total Outstanding': 'एकूण थकीत रक्कम',
  'Category Id': 'प्रकार क्रमांक',
  'Month': 'महिना',
  'Payment ID': 'देयक क्रमांक',
  'Select Supplier': 'पुरवठादार निवडा',
  'Select Category': 'प्रकार निवडा',
  'Description / Notes': 'वर्णन',
  'Expense Line Items': 'खर्चाच्या बाबी',
  'Indicative Total': 'संभाव्य एकूण',
  'Optional notes': 'ऐच्छिक टीप',
  'Item name': 'वस्तूचे नाव',
  'Unit (e.g. Kg)': 'एकक (e.g. Kg)',
  'Qty': 'प्रमाण',
  'Rate': 'दर',
  'Save Expense': 'खर्च जतन करा',
  'Cancel': 'रद्द करा',
  'Add Line Item': '',
  '← Back': '← मागे',
  'PAID': 'भरलेले',
  'PARTIALLY PAID': 'अंशतः भरलेले',
  'Remaining Budget': 'उर्वरित बजेट',
  'Expense': 'खर्च',
  'Payment Date': 'देयक दिनांक',
  'Export CSV': 'CSV निर्यात करा',
  'Export PDF': 'PDF निर्यात करा',
  'Export XLSX': 'XLSX निर्यात करा',
  'Contact Person': 'संपर्क साधायची व्यक्ती',
  'Email': 'ईमेल',
  'GSTIN (optional)': 'जीएसटी क्रमांक (वैकल्पिक)',
  '+ Add Supplier': '+ पुरवठादार तयार करा',
  '? If this supplier is referenced by existing expenses, deletion will be prevented to protect historical records.': '? जर या पुरवठादाराचा संदर्भ अस्तित्वात असलेला खर्चांमध्ये दिलेला असेल, तर ऐतिहासिक नोंदींचे रक्षण करण्यासाठी तो हटवण्यापासून रोखले जाईल',
  'Sign in to your account': 'तुमचे खाते उघडा',
  'Delete Supplier': 'पुरवठादार काढून टाका',
  'Save': 'जतन करा',
  'Construction site expense management': 'खर्च व्यवस्थापन प्रणाली',
  'Email address': 'ईमेल आयडी',
  'Password': 'पासवर्ड',
  'Sign in': 'खाते उघडा',
  'Enter your mail': 'तुमचा ईमेल प्रविष्ट करा',
  'Enter your password': 'तुमचा पासवर्ड प्रविष्ट करा',
  'Payment Amount (max:': 'देयक रक्कम (कमाल: ',
  'Payment Method': 'पेमेंट पद्धत',
  'Notes': 'नोंद',
  'Record payment': 'पेमेंट नोंदवा',
  'Edit Expense': 'खर्च संपादित करा',
  'Already Paid': 'यापूर्वी भरलेली रक्कम',
  'Save Changes': 'बदल जतन करा',
  'Edit Site Budget': 'बजेट बदला ',
  'Enter the approved cost budget for ': 'मंजूर खर्चाचे बजेट प्रविष्ट करा',
  'Budget Amount': 'बजेट रक्कम',
  'Save Budget': 'बजेट जतन करा',
  'Site Name': 'साइटचे नाव',
  'Client / Owner Name': 'क्लायंट/मालक',
  'State': 'राज्य',
  'City': 'शहर',
  'PIN Code': 'पिन कोड',
  'Site Cost Budget(₹)': 'जागेचे बजेट',
  'Project Start Date': 'कामाची सुरुवात तारीख', 
  'budget': ' बजेट',
  'records': ' नोंदी',
  'Total expenses, paid and outstanding per site':'प्रत्येक साइटसाठी एकूण खर्च, भरलेली रक्कम आणि थकीत रक्कम',
  'Supplier Expenses': 'पुरवठादाराचे खर्च',
  'Expense totals grouped by supplier':'पुरवठादारानुसार एकत्रित केलेला एकूण खर्च',
  'Category Expenses': 'श्रेणीनुसार खर्च',
  'Expense totals grouped by category': 'श्रेणीनुसार गटबद्ध केलेली खर्चाची एकूण रक्कम',
  'Monthly Expenses':'मासिक खर्च',
  'Month-wise expense trend':'महिन्यानुसार खर्चाचा कल',
  'Payment History':'देयक इतिहास',
  'Payment Mode': 'देयक पद्धत',
  'All recorded payments with details':'तपशिलांसह सर्व नोंदवलेले देयक',
  'Choose fields and filters for an administrator report':'अहवालासाठी फील्ड आणि फिल्टर निवडा',
  'Rows': 'ओळी',
  'Expense Number': 'खर्च क्रमांक',
  'Invoice Date': 'बिल दिनांक',
  'Subtotal':'उपमूल्य',
  'Total Amount':'एकूण रक्कम',
  'Created At': 'निर्मिती दिनांक',
  'Filter column': 'स्तंभ छाननी',
  'Site Type (optional)': 'साइट प्रकार (वैकल्पिक)',
  'Delete Category':'श्रेणी हटवा',
  '? If this category is used by existing expenses, deletion will be prevented.': '? जर ही श्रेणी अस्तित्वात असलेला खर्चासाठी वापरली गेली तर हटवणे प्रतिबंधित केले जाईल.',
  'Additional Charges': 'अतिरिक्त शुल्क',
  'Paid Amount': 'देय रक्कम',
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
  'Results': ' परिणाम',
  'Supplier expenses': 'पुरवठादारांचा खर्च',
  'Payment': 'देयक',
  'Date': 'दिनांक',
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
  'Delete': 'काढून टाका ',
  'Budget Utilization': 'बजेट वापर',
  'Category Name': 'खर्चाच्या श्रेणीचे नाव',
  'Site Expenses': 'साइट खर्च',
  'Manage expense categories and site types': 'खर्चाचे प्रकार आणि साइटचे प्रकार व्यवस्थापित करा',
  'View Details': 'तपशील पहा',
  'Generate and export operational reports': 'अहवाल तयार करा आणि डाउनलोड करा',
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
   'Expected Completion Date': 'अपेक्षित पूर्णता',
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
    'date': 'दिनांक',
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
    'Deactivate ': 'निष्क्रिय करा',
    '? Historical records will be preserved.': '? ऐतिहासिक दस्तऐवज जतन केले जातील',
    dashboard: 'डॅशबोर्ड',
    financialOverview: 'सर्व साइट्सचा आर्थिक आढावा',
    totalSites: 'एकूण साइट्स',
    totalExpenses: 'एकूण खर्च',
    totalPaid: 'एकूण भरलेले',
    sites: 'साइट्स',
    recentExpenses: 'अलीकडील खर्च',
    recentPayments: 'अलीकडील देयके',
    searchExpenses: 'खर्च शोधा...',
    searchPayments: 'देयके शोधा...',
    expenseNo: 'खर्च क्र.',
    noExpenses: 'कोणताही खर्च आढळला नाही.',
    noPayments: 'कोणतेही देयक आढळले नाही.',
    noSites: 'कोणतीही साइट आढळली नाही.',
    active: 'सक्रिय',
    inactive: 'निष्क्रिय',
    totalExpensesLabel: 'एकूण खर्च',
    totalPaidLabel: 'एकूण भरलेले',
    outstandingLabel: 'बाकी रक्कम',
    budgetUtilization: 'बजेट वापर',
    noBudget: 'बजेट सेट नाही',
    overBudgetBy: 'बजेटपेक्षा जास्त',
    viewDetails: 'तपशील पहा',
    prev: '← मागे',
    next: 'पुढे →',
    overBudgetWarning: 'बजेटपेक्षा जास्त आहे',
    navDashboard: 'डॅशबोर्ड',
    navSites: 'साइट्स',
    navSuppliers: 'पुरवठादार',
    navReports: 'अहवाल',
    navCategories: 'श्रेणी',
    signOut: 'साइन आउट',
    siteCode: 'साइट कोड',
    siteType: 'साइट प्रकार',
    
  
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

  useEffect(() => {
    langRef.current = lang;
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
