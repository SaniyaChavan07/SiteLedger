import { useCallback, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { clearToken, getToken, setToken } from '../api/apiClient';
import { fetchCurrentUser, loginRequest } from '../api/authApi';
import type { AuthUser } from '../types/auth';
import { AuthContext } from './authContext';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    let cancelled = false;

    async function restore() {
      const token = getToken();
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const profile = await fetchCurrentUser();
        if (!cancelled) {
          if (profile.is_active) {
            setUser(profile);
          } else {
            clearToken();
          }
        }
      } catch {
        if (!cancelled) clearToken();
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void restore();
    return () => { cancelled = true; };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const tokenData = await loginRequest({ email, password });
    setToken(tokenData.access_token);

    const profile = await fetchCurrentUser();
    if (!profile.is_active) {
      clearToken();
      throw new Error('Account is disabled');
    }

    if (profile.role !== 'ADMIN') {
      clearToken();
      throw new Error('Only administrator accounts can access SiteLedger');
    }

    setUser(profile);
    navigate('/admin', { replace: true });
  }, [navigate]);

  const logout = useCallback(() => {
    clearToken();
    setUser(null);
    navigate('/login', { replace: true });
  }, [navigate]);

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
