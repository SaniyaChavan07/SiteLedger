# SiteLedger

A full-stack web application for managing construction-site expenses,
supplier bills, expense approvals and manual supplier payments.

SiteLedger replaces paper registers, spreadsheets and informal
expense tracking with a structured, role-based workflow.

---

## User Roles

### ADMIN

- Create and manage user accounts and operator accounts
- Create and manage site types, construction sites and site budgets
- Assign one active operator per site and maintain assignment history
- Manage suppliers, expense categories and the materials catalogue
- Review submitted expenses and approve, return or reject them
- Record manual partial or full supplier payments
- View all expenses, payment history and financial dashboard summaries

### SITE_OPERATOR

- View currently assigned sites only
- Create expense drafts with multiple line items
- Upload supplier invoices and bills
- Save drafts and submit expenses for Admin approval
- Edit own expenses while status is DRAFT or RETURNED
- View own expense records, statuses and return or rejection reasons

Operators cannot approve expenses, record payments or access
any payment amounts or payment history.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, TypeScript, React Router, CSS |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | SQLite (development) → PostgreSQL (production) |
| Auth | JWT (access + refresh tokens), Argon2 password hashing |
| File storage | Local filesystem (development) → Private object storage (production) |
| Testing | Pytest, HTTPX |
| Source control | Git, GitHub |

---

## Main Features

- JWT authentication with access and refresh tokens
- Argon2 password hashing with password strength enforcement
- Role-based access control on every API route
- Site-assignment enforcement on every operator request
- Expense workflow: DRAFT → SUBMITTED → APPROVED / RETURNED / REJECTED
- Server-side expense total calculations using Decimal arithmetic
- Supplier bill upload with file-type and file-size validation
- Path-traversal protection on private file downloads
- Multiple partial payment support with overpayment rejection
- Payment status calculated automatically (NOT_PAID / PARTIALLY_PAID / PAID)
- Role-specific dashboards (Admin financial summary, Operator activity)
- Rate limiting on the login endpoint (brute-force protection)
- Security headers on every response (X-Frame-Options, HSTS in production)
- API docs hidden in production, CORS allowlist enforced

---

## Project Structure

```
siteledger/
├── siteledger-backend/          # FastAPI backend
│   ├── app/
│   │   ├── routers/             # Route handlers (one file per domain)
│   │   │   ├── users.py         # Auth + user management
│   │   │   ├── sites.py         # Sites + operator assignment
│   │   │   ├── suppliers.py     # Supplier CRUD
│   │   │   ├── categories.py    # Site types, categories, materials
│   │   │   ├── expenses.py      # Expense CRUD + invoice upload
│   │   │   ├── approvals.py     # Approve / return / reject
│   │   │   ├── payments.py      # Payment recording
│   │   │   └── dashboard.py     # Admin and operator dashboards
│   │   ├── services/
│   │   │   ├── expense_service.py
│   │   │   └── payment_service.py
│   │   ├── models.py            # SQLAlchemy ORM models
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── auth.py              # JWT + Argon2 helpers
│   │   ├── dependencies.py      # FastAPI dependency injection
│   │   ├── config.py            # Environment-based settings
│   │   ├── database.py          # SQLAlchemy engine + session
│   │   └── main.py              # App factory, middleware, router registration
│   ├── tests/                   # Pytest test suite
│   ├── Docs/
│   │   ├── SCOPE.md             # MVP scope and business rules
│   │   └── mvp-scope.md         # Detailed acceptance criteria
│   ├── uploads/                 # Private supplier bill storage (gitignored)
│   ├── seed.py                  # Development database seed script
│   ├── requirements.txt
│   └── .env.example             # Environment variable template
│
├── frontend/                    # React + Vite + TypeScript frontend
│   ├── src/
│   │   ├── api/                 # Axios/fetch API client modules
│   │   ├── components/          # Reusable UI components
│   │   ├── hooks/               # Custom React hooks
│   │   ├── layouts/             # Page layout wrappers
│   │   ├── pages/               # Route-level page components
│   │   └── types/               # TypeScript type definitions
│   └── .env.example             # Frontend environment variable template
│
├── .gitignore
└── README.md
```

---

## API Overview

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/api/auth/login` | Public | Obtain access + refresh tokens |
| POST | `/api/auth/refresh` | Public | Rotate tokens using refresh token |
| GET | `/api/auth/me` | Any | Current user profile |
| POST | `/api/auth/change-password` | Any | Change own password |
| GET/POST | `/api/users` | Admin | List and create users |
| GET/PUT | `/api/users/{id}` | Admin | Get and update a user |
| GET/POST | `/api/sites` | Admin/Operator | List and create sites |
| POST | `/api/sites/{id}/assign-operator` | Admin | Assign operator to site |
| GET/POST | `/api/suppliers` | Admin/Operator | Suppliers |
| GET/POST | `/api/categories` | Admin/Operator | Expense categories |
| GET/POST | `/api/materials` | Admin/Operator | Materials catalogue |
| GET/POST | `/api/site-types` | Admin/Operator | Site types |
| GET/POST | `/api/expenses` | Admin/Operator | Expenses |
| POST | `/api/expenses/{id}/submit` | Operator | Submit for approval |
| POST | `/api/expenses/{id}/upload-invoice` | Operator | Attach supplier bill |
| GET | `/api/expenses/{id}/invoice` | Admin/Operator | Download invoice |
| POST | `/api/expenses/{id}/approve` | Admin | Approve expense |
| POST | `/api/expenses/{id}/return` | Admin | Return with reason |
| POST | `/api/expenses/{id}/reject` | Admin | Reject with reason |
| GET/POST | `/api/expenses/{id}/payments` | Admin | Payments for expense |
| GET | `/api/dashboard/admin` | Admin | Financial summary |
| GET | `/api/dashboard/operator` | Operator | Activity summary |

---

## Getting Started (Development)

### Backend

```bash
cd siteledger-backend

# Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env and set a strong SECRET_KEY

# Seed the development database
python seed.py

# Start the development server
uvicorn app.main:app --reload
```

API docs available at `http://localhost:8000/docs` (development only).

Default seed credentials (development only — change before any real use):

| Role | Email | Password |
|---|---|---|
| Admin | admin@siteledger.com | Admin@123 |
| Operator | sam@siteledger.com | Sam@123 |

### Frontend

The frontend scaffold will be created on Day 4 using Vite.
The `frontend/src/` folder structure is already in place.

---

## Development Status

| Area | Status |
|---|---|
| Backend API | Complete |
| Authentication (JWT + Argon2 + refresh tokens) | Complete |
| User management | Complete |
| Site and site-type management | Complete |
| Operator assignment | Complete |
| Supplier management | Complete |
| Expense categories and materials | Complete |
| Expense CRUD and workflow | Complete |
| Invoice upload and download | Complete |
| Approval workflow | Complete |
| Payment recording | Complete |
| Role-specific dashboards | Complete |
| Security hardening | Complete |
| Backend tests | In progress |
| Frontend scaffold | Day 4 |
| Frontend implementation | Pending |
| Production database (PostgreSQL) | Pending |
| Production file storage | Pending |
| Deployment | Pending |

---

## Security Notes

- Never commit `.env` files. Use `.env.example` as the template.
- Generate `SECRET_KEY` with: `python -c "import secrets; print(secrets.token_hex(32))"`
- The application enforces a strong `SECRET_KEY` when `ENVIRONMENT=production`.
- Supplier invoice files are stored outside the web root and require authentication to download.
- API documentation is disabled in production (`ENVIRONMENT=production`).



# SiteLedger – MVP Scope Document

## 1. Product Overview

SiteLedger is a construction-site expense management
web application.

It replaces manual expense registers, spreadsheets
and WhatsApp-based expense tracking.

The system allows administrators to manage sites,
operators, suppliers, budgets, expenses and payments.

Site operators can record expenses and submit
supplier bills for administrative approval.

## 2. User Roles

### ADMIN

- Manage users and site operators.
- Create and manage site types.
- Create and manage construction sites.
- Assign operators to sites.
- Manage suppliers and expense categories.
- Configure site-level budgets.
- Review submitted expenses.
- Approve, return or reject expenses.
- Record manual supplier payments.
- View payment history and outstanding balances.
- View all sites and financial summaries.

### SITE_OPERATOR

- View currently assigned sites.
- Create expense records.
- Add multiple expense line items.
- Upload supplier bills.
- Save and edit their own drafts.
- Submit expenses for approval.
- Edit their own returned expenses.
- View their expense statuses and decision reasons.

Operators cannot approve expenses, record payments
or access financial payment information.

## 3. Expense Approval Statuses

- DRAFT
- SUBMITTED
- RETURNED
- APPROVED
- REJECTED

Only the expense creator can edit an expense
while it is DRAFT or RETURNED.

RETURNED and REJECTED decisions require a reason.

RETURNED expenses can be corrected and resubmitted.

## 4. Payment Statuses

- NOT_PAID
- PARTIALLY_PAID
- PAID

Only administrators can record payments.

Payments are allowed only for APPROVED expenses.

Multiple partial payments are supported.

Payment totals and outstanding balances are
calculated from payment records.

Overpayments must be rejected.

No payment gateway or bank integration is included.

## 5. Expense Information

Each expense contains:

- Construction site
- Supplier
- Expense category
- Optional contract
- Expense date
- Description
- One or more line items
- Supplier invoice/bill attachments
- Approval status
- Creation and update timestamps

Each line item contains:

- Item name
- Unit
- Quantity
- Unit price
- Line total

Item names and units must be saved as snapshots.

Money must use decimal/numeric database types.

The backend calculates expense totals.

## 6. Site and Budget Management

- Admin creates construction sites.
- Each site belongs to a site type.
- Each site has an approved-cost budget.
- Each site has at most one active operator.
- One operator can manage multiple sites.
- Previous operator assignments are preserved.
- Contract value remains separate from site budget.

## 7. Security Requirements

- JWT-based authentication.
- Argon2 password hashing.
- Role-based access control.
- Site-assignment authorization.
- Expense creator authorization.
- Private invoice storage.
- Protected invoice downloads.
- Backend-side validation.
- Secure environment variables.
- HTTPS in production.
- CORS origin allowlist.
- Operators must never receive payment amounts,
  payment references or payment history.

## 8. MVP Features Included

- Authentication and authorization.
- Admin and operator dashboards.
- User management.
- Site type management.
- Construction site management.
- Operator assignment and history.
- Supplier management.
- Expense category management.
- Site-level budget management.
- Expense creation and editing.
- Multiple expense line items.
- Private supplier bill uploads.
- Expense approval workflow.
- Manual partial and full payments.
- Payment history for administrators.
- Outstanding balance calculation.
- Role-specific expense views.

## 9. Features Excluded From MVP

- Inventory and stock management.
- Payment gateway integration.
- Bank account integration.
- Kubernetes and microservices.
- Complex analytics.
- PDF and Excel exports.
- Email/SMS notifications.
- Mobile native applications.
- Automated supplier payments.
- Statutory tax invoice generation.

## 10. Technical Stack

Frontend:
- React
- Vite
- TypeScript
- React Router
- CSS

Backend:
- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic

Database:
- PostgreSQL

Authentication:
- JWT
- Argon2

Testing:
- Pytest
- Frontend utility/component tests where useful
- End-to-end workflow testing

Version Control:
- Git
- GitHub

Deployment:
- Managed frontend hosting
- Managed Python application hosting
- Managed PostgreSQL
- Private object storage for uploaded bills

## 11. Acceptance Criteria

1. Admin can create and manage construction sites.
2. Admin can create operators and assign them to sites.
3. A site cannot have more than one active operator.
4. Operators can access only currently assigned sites.
5. Operators can create expenses with multiple line items.
6. Expense totals are calculated by the backend.
7. Operators can upload supplier bills privately.
8. Operators can submit expenses for approval.
9. Admin can approve, return or reject expenses.
10. Return and rejection decisions require reasons.
11. Returned expenses can be corrected and resubmitted.
12. Admin can record multiple partial payments.
13. Payments cannot exceed the outstanding amount.
14. Payment status is calculated automatically.
15. Operators cannot access payment information.
16. Admin can view payment history and outstanding amounts.
17. Expense and payment data persist in PostgreSQL.
18. Application works on desktop, tablet and mobile.
19. Protected API routes enforce authentication and
    authorization.
20. The application can be deployed to production
    with private invoice storage.

## 12. Definition of Done

The MVP is considered complete when:

- Admin and operator workflows work end-to-end.
- Role and site restrictions are verified.
- Expense calculations are accurate.
- Approval and payment workflows are correct.
- Uploaded files remain private.
- Backend tests pass.
- Production deployment is functional.
- Production environment secrets are protected.
- Setup and deployment instructions are documented.