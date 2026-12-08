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
  NotFoundPage,
  OperatorDashboardPage,
  SiteDetailPage,
  SitesPage,
  SuppliersPage,
  UsersPage,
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
                <Route path='suppliers'           element={<SuppliersPage />} />
                <Route path='categories'          element={<CategoriesPage />} />
                <Route path='expenses'            element={<AdminExpensesPage />} />
                <Route path='expenses/:id'        element={<AdminExpenseReviewPage />} />
                <Route path='approvals'           element={<AdminPendingPage />} />
                <Route path='approvals/:id'       element={<AdminExpenseReviewPage />} />
                {/* Payment management — list and per-expense detail */}
                <Route path='payments'            element={<AdminPaymentsPage />} />
                <Route path='payments/:expenseId' element={<AdminPaymentsPage />} />
              </Route>
            </Route>
          </Route>

          {/* Operator area */}
          <Route element={<RequireAuth />}>
            <Route element={<RequireRole role='SITE_OPERATOR' fallback='/admin' />}>
              <Route path='/operator' element={<OperatorLayout />}>
                <Route index element={<OperatorDashboardPage />} />
                <Route path='my-sites'                element={<PlaceholderPage title='My Sites' />} />
                <Route path='my-expenses'             element={<MyExpensesPage />} />
                <Route path='my-expenses/new'         element={<ExpenseFormPage />} />
                <Route path='my-expenses/:id'         element={<ExpenseDetailPage />} />
                <Route path='my-expenses/:id/edit'    element={<ExpenseFormPage />} />
              </Route>
            </Route>
          </Route>

          <Route path='*' element={<NotFoundPage />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}

function PlaceholderPage({ title }: { title: string }) {
  return (
    <div style={{ padding: '2rem', color: 'var(--color-text-secondary)' }}>
      <h2 style={{ marginBottom: '0.5rem' }}>{title}</h2>
      <p>This page will be implemented in a later sprint.</p>
    </div>
  );
}
