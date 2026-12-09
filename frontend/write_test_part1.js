const fs = require('fs');
const path = require('path');

// Read the >=0 version that was wrongly written
const GEQ = '\u2265'; // >=

const header = [
  "/**",
  " * Day 9 / Day 10 - Expense management tests.",
  " *",
  " * Router architecture:",
  " *   renderWithOperator(ui, path) and renderWithAdmin(ui, path) each provide",
  " *   exactly ONE MemoryRouter + AuthProvider.  Tests MUST NOT wrap the",
  " *   component in an additional MemoryRouter - pass the initial path as the",
  " *   second argument.  Nesting two routers throws at runtime in React Router v7.",
  " *",
  " * Fix notes:",
  " *   - Validation tests use getByRole('option', {name:/Alpha Site/}) instead",
  " *     of getByText('Alpha Site') because the option full text is",
  " *     'ALP-001 - Alpha Site' and exact matching would fail.",
  " *   - approveExpense assertion uses toHaveBeenCalledWith(3, null).",
  " */",
  "",
  "import { render, screen, waitFor, fireEvent } from '@testing-library/react';",
  "import userEvent from '@testing-library/user-event';",
  "import { MemoryRouter, Routes, Route } from 'react-router-dom';",
  "import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';",
  "import * as expenseApi from '../api/expenseApi';",
  "import * as siteApi from '../api/siteApi';",
  "import * as supplierApi from '../api/supplierApi';",
  "import * as categoryApi from '../api/categoryApi';",
  "import * as userApi from '../api/userApi';",
  "import * as authApi from '../api/authApi';",
  "import { AuthProvider } from '../auth/AuthProvider';",
  "import {",
  "  ExpenseFormPage,",
  "  ExpenseDetailPage,",
  "  MyExpensesPage,",
  "  AdminPendingPage,",
  "  AdminExpenseReviewPage,",
  "} from '../pages/expenses';",
  "import { RequireRole } from '../guards';",
  "import {",
  "  MOCK_ADMIN_USER,",
  "  MOCK_OPERATOR_USER,",
  "  setMockToken,",
  "  renderWithProviders,",
  "} from './helpers';",
  "import type { OperatorExpenseOut, AdminExpenseOut, ApprovalEventOut } from '../types/expenses';"
].join('\n');

fs.writeFileSync(
  path.join(__dirname, 'src/tests/expenses.test.tsx'),
  header + '\n',
  'utf8'
);
console.log('Header written');
