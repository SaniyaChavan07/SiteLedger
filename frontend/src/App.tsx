import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './auth';
import { RequireAuth, RequireRole, RedirectIfAuth } from './guards';
import { AdminLayout } from './layouts';
import {
  AdminDashboardPage,
  CategoriesPage,
  LoginPage,
  NotFoundPage,
  SiteDetailPage,
  SitesPage,
  ReportsPage,
  SuppliersPage,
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
            <Route element={<RequireRole role='ADMIN' fallback='/login' />}>
              <Route path='/admin' element={<AdminLayout />}>
                <Route index element={<AdminDashboardPage />} />
                <Route path='sites'                 element={<SitesPage />} />
                <Route path='sites/:siteId'          element={<SiteDetailPage />} />
                <Route path='suppliers'              element={<SuppliersPage />} />
                <Route path='reports'               element={<ReportsPage />} />
                <Route path='settings/categories'   element={<CategoriesPage />} />
              </Route>
            </Route>
          </Route>

          <Route path='*' element={<NotFoundPage />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
