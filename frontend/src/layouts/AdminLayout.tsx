import { Outlet } from 'react-router-dom';
import { AppLayout } from './AppLayout';
import {
  IconDashboard,
  IconSites,
  IconUsers,
  IconSuppliers,
  IconCategories,
  IconExpenses,
  IconApprovals,
  IconPayments,
  IconReports,
  IconActivity,
  IconAssignments,
  IconLedger,
} from './icons';

const ADMIN_NAV = [
  { label: 'Dashboard',  to: '/admin',            icon: <IconDashboard /> },
  { label: 'Sites',      to: '/admin/sites',      icon: <IconSites /> },
  { label: 'Users',      to: '/admin/users',      icon: <IconUsers /> },
  { label: 'Assignments', to: '/admin/assignments', icon: <IconAssignments /> },
  { label: 'Suppliers',  to: '/admin/suppliers',  icon: <IconSuppliers /> },
  { label: 'Categories', to: '/admin/categories', icon: <IconCategories /> },
  { label: 'Expenses',   to: '/admin/expenses',   icon: <IconExpenses /> },
  { label: 'Approvals',  to: '/admin/approvals',  icon: <IconApprovals /> },
  { label: 'Payments',   to: '/admin/payments',   icon: <IconPayments /> },
  { label: 'Payment Ledger', to: '/admin/payments/ledger', icon: <IconLedger /> },
  { label: 'Reports',    to: '/admin/reports',    icon: <IconReports /> },
  { label: 'Activity',   to: '/admin/activity',   icon: <IconActivity /> },
];

export function AdminLayout() {
  return (
    <AppLayout navItems={ADMIN_NAV}>
      <Outlet />
    </AppLayout>
  );
}
