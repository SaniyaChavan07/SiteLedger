/** Exact shapes returned by the FastAPI backend.
 *  Field names match the Pydantic schemas in backend/app/schemas/auth.py */

export type UserRole = 'ADMIN' | 'SITE_OPERATOR';

/** POST /api/v1/auth/login -> TokenResponse */
export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_at: string; // ISO datetime string
}

/** GET /api/v1/auth/me -> UserResponse */
export interface AuthUser {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

/** Shape stored in AuthContext */
export interface AuthState {
  user: AuthUser | null;
  /** true while checking sessionStorage / calling /me on startup */
  loading: boolean;
}
