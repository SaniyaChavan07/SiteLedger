import { Outlet } from 'react-router-dom';
import { AppLayout } from './AppLayout';
import {
  IconDashboard,
  IconSites,
  IconReports,
  IconCategories,
} from './icons';

const ADMIN_NAV = [
  { label: 'Dashboard', to: '/admin',                     icon: <IconDashboard /> },
  { label: 'Sites',     to: '/admin/sites',               icon: <IconSites /> },
  { label: 'Reports',   to: '/admin/reports',             icon: <IconReports /> },
  { label: 'Settings',  to: '/admin/settings/categories', icon: <IconCategories /> },
];

export function AdminLayout() {
  return (
    <AppLayout navItems={ADMIN_NAV}>
      <Outlet />
    </AppLayout>
  );
}
