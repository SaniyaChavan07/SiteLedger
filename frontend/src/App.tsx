import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth';
import { RequireAuth, RequireRole, RedirectIfAuth } from './guards';
import { AdminLayout, OperatorLayout } from './layouts';
import {
  AdminDashboardPage,
  AdminExpensesPage,
  AdminExpenseReviewPage,
  AdminPendingPage,
  AdminPaymentsPage,
  CategoriesPage,
  ExpenseDetailPage,
  ExpenseFormPage,
  LoginPage,
  MyExpensesPage,
  MySitesPage,
  NotFoundPage,
  OperatorDashboardPage,
  OperatorSiteDetailPage,
  SiteDetailPage,
  SitesPage,
  SuppliersPage,
  UsersPage,
  ActivityPage,
  NotificationsPage,
  ReportsPage,
  UserDetailPage,
  AssignmentHistoryPage,
  PaymentLedgerPage,
} from './pages';
import './App.css';

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path='/' element={<Navigate to='/login' replace />} />

          <Route
            path='/login'
            element={
              <RedirectIfAuth>
                <LoginPage />
              </RedirectIfAuth>
            }
          />

          {/* Admin area */}
          <Route element={<RequireAuth />}>
            <Route element={<RequireRole role='ADMIN' fallback='/operator' />}>
              <Route path='/admin' element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path='sites'               element={<SitesPage />} />
                <Route path='sites/:siteId'        element={<SiteDetailPage />} />
                <Route path='users'               element={<UsersPage />} />
                <Route path='users/:userId'        element={<UserDetailPage />} />
                <Route path='assignments'          element={<AssignmentHistoryPage />} />
                <Route path='suppliers'           element={<SuppliersPage />} />
                <Route path='categories'          element={<CategoriesPage />} />
                <Route path='expenses'            element={<AdminExpensesPage />} />
                <Route path='expenses/:id'        element={<AdminExpenseReviewPage />} />
                <Route path='approvals'           element={<AdminPendingPage />} />
                <Route path='approvals/:id'       element={<AdminExpenseReviewPage />} />
                <Route path='payments'            element={<AdminPaymentsPage />} />
                <Route path='payments/ledger'     element={<PaymentLedgerPage />} />
                <Route path='payments/:expenseId' element={<AdminPaymentsPage />} />
                <Route path='reports'             element={<ReportsPage />} />
                <Route path='activity'             element={<ActivityPage />} />
                <Route path='notifications'        element={<NotificationsPage />} />
              </Route>
            </Route>
          </Route>

          {/* Operator area */}
          <Route element={<RequireAuth />}>
            <Route element={<RequireRole role='SITE_OPERATOR' fallback='/admin' />}>
              <Route path='/operator' element={<OperatorLayout />}>
                <Route index element={<OperatorDashboardPage />} />
                <Route path='my-sites'                element={<MySitesPage />} />
                <Route path='sites/:siteId'           element={<OperatorSiteDetailPage />} />
                <Route path='my-expenses'             element={<MyExpensesPage />} />
                <Route path='my-expenses/new'         element={<ExpenseFormPage />} />
                <Route path='my-expenses/:id'         element={<ExpenseDetailPage />} />
                <Route path='my-expenses/:id/edit'    element={<ExpenseFormPage />} />
                <Route path='reports'                 element={<ReportsPage />} />
                <Route path='activity'                element={<ActivityPage />} />
                <Route path='notifications'           element={<NotificationsPage />} />
              </Route>
            </Route>
          </Route>

          <Route path='*' element={<NotFoundPage />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
