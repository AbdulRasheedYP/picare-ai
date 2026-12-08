import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refreshSession = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiRequest('/auth/me');
      setUser(data.user);
      setOrganizations(data.organizations || []);
    } catch {
      setUser(null);
      setOrganizations([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (window.Pi && typeof window.Pi.init === 'function') {
      window.Pi.init({
        version: '2.0',
        sandbox: import.meta.env.VITE_PI_SANDBOX === 'true',
      });
    }
    refreshSession();
  }, [refreshSession]);

  const signInWithPi = useCallback(async () => {
    setError(null);
    if (!window.Pi || typeof window.Pi.authenticate !== 'function') {
      throw new Error('Pi Browser SDK is unavailable in this browser.');
    }
    const authResult = await window.Pi.authenticate(['username'], () => {});
    const data = await apiRequest('/auth/pi', {
      method: 'POST',
      body: JSON.stringify({ access_token: authResult.accessToken }),
    });
    setUser(data.user);
    await refreshSession();
    return data.user;
  }, [refreshSession]);

  const signOut = useCallback(async () => {
    await apiRequest('/auth/logout', { method: 'POST' });
    setUser(null);
    setOrganizations([]);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        loading,
        error,
        signInWithPi,
        signOut,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
