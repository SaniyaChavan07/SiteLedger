import { writeFileSync, readFileSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';
const __dirname = dirname(fileURLToPath(import.meta.url));

// Read current file
let content = readFileSync(join(__dirname, 'src/tests/expenses.test.tsx'), 'utf8');

// Replace the render helpers to support optional routePattern
// The helpers currently just wrap in MemoryRouter.
// For components using useParams we need to provide a Route with the path pattern.
// Add a routePattern 3rd argument that wraps the component in Routes/Route.

const oldHelpers = `// -- Render helpers ----------------------------------------------------------
// Each provides exactly ONE MemoryRouter + AuthProvider.
// Tests pass route path as the SECOND argument; never wrap component in another router.

function renderWithOperator(ui: React.ReactElement, path = '/') {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}

function renderWithAdmin(ui: React.ReactElement, path = '/') {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{ui}</AuthProvider>
    </MemoryRouter>
  );
}`;

const newHelpers = `// -- Render helpers ----------------------------------------------------------
// Each provides exactly ONE MemoryRouter + AuthProvider.
// Pass route path as the SECOND argument; pass route pattern as the THIRD argument
// when the component uses useParams() (e.g., ':id', ':id/edit').
// Never wrap the component in an additional MemoryRouter.

function renderWithOperator(
  ui: React.ReactElement,
  path = '/',
  routePattern?: string
) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_OPERATOR_USER);
  const wrapped = routePattern ? (
    <Routes>
      <Route path={routePattern} element={ui} />
    </Routes>
  ) : ui;
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{wrapped}</AuthProvider>
    </MemoryRouter>
  );
}

function renderWithAdmin(
  ui: React.ReactElement,
  path = '/',
  routePattern?: string
) {
  setMockToken();
  vi.spyOn(authApi, 'fetchCurrentUser').mockResolvedValue(MOCK_ADMIN_USER);
  const wrapped = routePattern ? (
    <Routes>
      <Route path={routePattern} element={ui} />
    </Routes>
  ) : ui;
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>{wrapped}</AuthProvider>
    </MemoryRouter>
  );
}`;

content = content.replace(oldHelpers, newHelpers);

// Now update each call that needs useParams to pass the route pattern as 3rd arg.
// ExpenseFormPage edit: path '/operator/my-expenses/1/edit', pattern ':id/edit' (relative)
content = content.replace(
  "renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/1/edit');",
  "renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/1/edit', '/operator/my-expenses/:id/edit');"
);
content = content.replace(
  "renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/3/edit');",
  "renderWithOperator(<ExpenseFormPage />, '/operator/my-expenses/3/edit', '/operator/my-expenses/:id/edit');"
);

// ExpenseDetailPage: path '/operator/my-expenses/N', pattern ':id' or full pattern
const detailPaths = [
  ['/operator/my-expenses/2', '/operator/my-expenses/:id'],
  ['/operator/my-expenses/3', '/operator/my-expenses/:id'],
  ['/operator/my-expenses/1', '/operator/my-expenses/:id'],
  ['/operator/my-expenses/999', '/operator/my-expenses/:id'],
];
// Replace all ExpenseDetailPage calls with paths that need params
content = content.replace(
  /renderWithOperator\(<ExpenseDetailPage \/>, '(\/operator\/my-expenses\/\d+)'\)/g,
  (match, path) => {
    return `renderWithOperator(<ExpenseDetailPage />, '${path}', '/operator/my-expenses/:id')`;
  }
);

// AdminExpenseReviewPage: path '/admin/approvals/3', pattern '/admin/approvals/:id'
content = content.replace(
  /renderWithAdmin\(<AdminExpenseReviewPage \/>, '(\/admin\/approvals\/\d+)'\)/g,
  (match, path) => {
    return `renderWithAdmin(<AdminExpenseReviewPage />, '${path}', '/admin/approvals/:id')`;
  }
);

writeFileSync(join(__dirname, 'src/tests/expenses.test.tsx'), content, 'utf8');
console.log('Helpers updated with routePattern support');
console.log('Lines:', content.split('\n').length);
