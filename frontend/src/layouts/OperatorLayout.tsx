import { Outlet } from 'react-router-dom';
import { AppLayout } from './AppLayout';
import { IconDashboard, IconMySites, IconMyExpenses } from './icons';

const OPERATOR_NAV = [
  { label: 'Dashboard',   to: '/operator',          icon: <IconDashboard /> },
  { label: 'My Sites',    to: '/operator/my-sites',    icon: <IconMySites /> },
  { label: 'My Expenses', to: '/operator/my-expenses', icon: <IconMyExpenses /> },
];

export function OperatorLayout() {
  return (
    <AppLayout navItems={OPERATOR_NAV}>
      <Outlet />
    </AppLayout>
  );
}
