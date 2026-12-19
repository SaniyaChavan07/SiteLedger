import { Outlet } from 'react-router-dom';
import { AppLayout } from './AppLayout';
import {
  IconDashboard,
  IconSites,
  IconReports,
  IconCategories,
  IconSuppliers,
} from './icons';
import { useLanguage } from '../i18n/LanguageContext';

export function AdminLayout() {
  const { t } = useLanguage();
  const ADMIN_NAV = [
    { label: t.navDashboard, to: '/admin', icon: <IconDashboard /> },
    { label: t.navSites, to: '/admin/sites', icon: <IconSites /> },
    { label: t.navSuppliers, to: '/admin/suppliers', icon: <IconSuppliers /> },
    { label: t.navReports, to: '/admin/reports', icon: <IconReports /> },
    { label: t.navCategories, to: '/admin/settings/categories', icon: <IconCategories /> },
  ];
  return (
    <AppLayout navItems={ADMIN_NAV}>
      <Outlet />
    </AppLayout>
  );
}
