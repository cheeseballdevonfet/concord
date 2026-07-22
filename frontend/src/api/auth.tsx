// Auth context: boots by asking /api/auth/me/ (which also seeds the CSRF
// cookie), then exposes login/logout for the shell + Login screen. The shell
// is role-gated off state.user.role.
import {
  createContext, useCallback, useContext, useEffect, useState,
} from 'react';
import type { ReactNode } from 'react';
import { ApiError, api } from './client';
import type { Me } from './types';

export type AuthState =
  | { status: 'loading' }
  | { status: 'anon' }
  | { status: 'authed'; user: Me };

interface AuthContextValue {
  state: AuthState;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  // True from a successful login() until the welcome splash acknowledges it
  // (clearJustLoggedIn). A restored session (page refresh) never sets it - it
  // marks the explicit login EVENT, not the authed state.
  justLoggedIn: boolean;
  clearJustLoggedIn: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: 'loading' });
  const [justLoggedIn, setJustLoggedIn] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const me = await api.getMe();
      setState(
        me.authenticated && me.user
          ? { status: 'authed', user: me.user }
          : { status: 'anon' },
      );
    } catch {
      setState({ status: 'anon' });
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (username: string, password: string) => {
    const me = await api.login(username, password);
    if (me.authenticated && me.user) {
      setState({ status: 'authed', user: me.user });
      setJustLoggedIn(true);
    } else {
      throw new ApiError(400, 'Login did not open a session.');
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setState({ status: 'anon' });
      setJustLoggedIn(false);
    }
  }, []);

  const clearJustLoggedIn = useCallback(() => setJustLoggedIn(false), []);

  return (
    <AuthContext.Provider
      value={{ state, login, logout, justLoggedIn, clearJustLoggedIn }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider');
  return ctx;
}
