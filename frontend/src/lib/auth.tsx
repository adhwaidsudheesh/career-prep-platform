import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { api, clearStoredToken, getStoredToken, setStoredToken } from './api';
import type { Profile, User } from './types';

interface AuthContextValue {
  user: User | null;
  profile: Profile | null;
  loading: boolean;
  login: (email: string, password: string, rememberMe: boolean) => Promise<void>;
  register: (name: string, email: string, password: string) => Promise<void>;
  logout: () => void;
  refreshProfile: () => Promise<Profile | null>;
  setProfile: (p: Profile) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);

  async function refreshProfile() {
    if (!getStoredToken()) return null;
    try {
      const p = await api.getProfile();
      setProfile(p);
      return p;
    } catch {
      return null;
    }
  }

  useEffect(() => {
    let active = true;
    async function boot() {
      const token = getStoredToken();
      if (!token) {
        if (active) setLoading(false);
        return;
      }
      try {
        const me = await api.me();
        if (!active) return;
        setUser(me);
        const p = await api.getProfile();
        if (active) setProfile(p);
      } catch {
        clearStoredToken();
        if (active) {
          setUser(null);
          setProfile(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    boot();
    return () => {
      active = false;
    };
  }, []);

  async function login(email: string, password: string, rememberMe: boolean) {
    const res = await api.login(email, password, rememberMe);
    setStoredToken(res.access_token, rememberMe);
    setUser(res.user);
    const p = await api.getProfile();
    setProfile(p);
  }

  async function register(name: string, email: string, password: string) {
    const res = await api.register(name, email, password);
    setStoredToken(res.access_token, true);
    setUser(res.user);
    const p = await api.getProfile();
    setProfile(p);
  }

  function logout() {
    clearStoredToken();
    setUser(null);
    setProfile(null);
  }

  return (
    <AuthContext.Provider
      value={{ user, profile, loading, login, register, logout, refreshProfile, setProfile }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
