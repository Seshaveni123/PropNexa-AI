import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';

export type UserRole = 'admin' | 'buyer' | 'sales_manager' | 'sales_rep';

export interface AuthUser {
  id: number;
  agency_id?: number;
  agency_name?: string;
  email: string;
  name: string;
  company: string;
  role: UserRole;
  created_at?: string;
}

interface AuthState {
  user: AuthUser | null;
  token: string | null;
  loading: boolean;
  initializing: boolean;
  error: string | null;
  sessionNotice: string | null;
  justLoggedOut: boolean;
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string, portal?: 'user' | 'admin') => Promise<AuthUser>;
  signup: (data: SignupData) => Promise<string>;
  logout: () => void;
  clearError: () => void;
  clearSessionNotice: () => void;
  updateUser: (user: AuthUser) => void;
  isAuthenticated: boolean;
}

export interface SignupData {
  name: string;
  email: string;
  company?: string;
  password: string;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const TOKEN_KEY = 'propnexa_auth_token';
export const USER_KEY = 'propnexa_auth_user';
export const SESSION_EXPIRED_EVENT = 'propnexa:session-expired';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

function extractErrorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === 'string' && detail.trim()) return detail;
  }
  return fallback;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [state, setState] = useState<AuthState>(() => {
    try {
      const token = sessionStorage.getItem(TOKEN_KEY);
      const userRaw = sessionStorage.getItem(USER_KEY);
      const user = userRaw ? (JSON.parse(userRaw) as AuthUser) : null;
      return {
        user,
        token,
        loading: false,
        initializing: Boolean(token),
        error: null,
        sessionNotice: null,
        justLoggedOut: false,
      };
    } catch {
      return {
        user: null,
        token: null,
        loading: false,
        initializing: false,
        error: null,
        sessionNotice: null,
        justLoggedOut: false,
      };
    }
  });

  const clearSessionStorage = useCallback(() => {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
  }, []);

  // Validate existing JWT against /api/auth/me on initial mount
  useEffect(() => {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (!token) {
      setState((s) => ({ ...s, initializing: false }));
      return;
    }

    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (cancelled) return;
        if (res.ok) {
          const user = (await res.json()) as AuthUser;
          sessionStorage.setItem(USER_KEY, JSON.stringify(user));
          setState((s) => ({ ...s, user, token, initializing: false }));
        } else {
          clearSessionStorage();
          setState((s) => ({
            ...s,
            user: null,
            token: null,
            initializing: false,
            sessionNotice:
              res.status === 401
                ? 'Your session has expired. Please sign in again.'
                : null,
          }));
        }
      } catch {
        if (!cancelled) {
          setState((s) => ({ ...s, initializing: false }));
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [clearSessionStorage]);

  // Listen for 401 responses emitted by apiClient
  useEffect(() => {
    const onSessionExpired = (ev: Event) => {
      const custom = ev as CustomEvent<{ message?: string }>;
      clearSessionStorage();
      setState((s) => ({
        ...s,
        user: null,
        token: null,
        loading: false,
        initializing: false,
        sessionNotice:
          custom.detail?.message || 'Your session expired. Please sign in again.',
      }));
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
  }, [clearSessionStorage]);

  const login = useCallback(
    async (
      email: string,
      password: string,
      portal?: 'user' | 'admin'
    ): Promise<AuthUser> => {
      setState((s) => ({ ...s, loading: true, error: null, sessionNotice: null }));
      const loginPath =
        portal === 'user'
          ? '/auth/user/login'
          : portal === 'admin'
          ? '/auth/admin/login'
          : '/auth/login';
      try {
        const res = await fetch(`${API_BASE}${loginPath}`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password }),
        });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(extractErrorMessage(body, 'Invalid email or password.'));
      }

      const data = (await res.json()) as { access_token: string; user: AuthUser };
      sessionStorage.setItem(TOKEN_KEY, data.access_token);
      sessionStorage.setItem(USER_KEY, JSON.stringify(data.user));
      setState({
        user: data.user,
        token: data.access_token,
        loading: false,
        initializing: false,
        error: null,
        sessionNotice: null,
        justLoggedOut: false,
      });
      return data.user;
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Unable to sign in. Check that the PropNexa backend is running.';
      setState((s) => ({ ...s, loading: false, error: message }));
      throw err;
    }
  }, []);

  const signup = useCallback(async (data: SignupData): Promise<string> => {
    setState((s) => ({ ...s, loading: true, error: null, sessionNotice: null }));
    try {
      const res = await fetch(`${API_BASE}/auth/buyer/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: data.name,
          email: data.email,
          password: data.password,
        }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(extractErrorMessage(body, 'Registration failed. Please try again.'));
      }

      const result = (await res.json()) as { message?: string };
      clearSessionStorage();
      setState((s) => ({
        ...s,
        user: null,
        token: null,
        loading: false,
        initializing: false,
        error: null,
      }));
      return result.message || 'Account created successfully. Please sign in.';
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : 'Unable to create account. Check that the PropNexa backend is running.';
      setState((s) => ({ ...s, loading: false, error: message }));
      throw err;
    }
  }, [clearSessionStorage]);

  const logout = useCallback(() => {
    clearSessionStorage();
    setState({
      user: null,
      token: null,
      loading: false,
      initializing: false,
      error: null,
      sessionNotice: null,
      justLoggedOut: true,
    });
  }, [clearSessionStorage]);

  useEffect(() => {
    if (!state.justLoggedOut) return;
    const t = setTimeout(() => {
      setState((s) => (s.justLoggedOut ? { ...s, justLoggedOut: false } : s));
    }, 250);
    return () => clearTimeout(t);
  }, [state.justLoggedOut]);

  const clearError = useCallback(() => {
    setState((s) => ({ ...s, error: null }));
  }, []);

  const clearSessionNotice = useCallback(() => {
    setState((s) => ({ ...s, sessionNotice: null }));
  }, []);

  const updateUser = useCallback((user: AuthUser) => {
    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    setState((s) => ({ ...s, user }));
  }, []);

  return (
    <AuthContext.Provider
      value={{
        ...state,
        login,
        signup,
        logout,
        clearError,
        clearSessionNotice,
        updateUser,
        isAuthenticated: !!state.token && !!state.user,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextValue => {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
};
