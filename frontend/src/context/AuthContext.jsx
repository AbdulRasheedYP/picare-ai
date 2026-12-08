import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { fetchMe, loginDevMock, loginWithPi, logout } from '../api/authApi';
import { completePiPayment } from '../api/paymentsApi';

const AuthContext = createContext(null);

const DEV_MOCK_ENABLED =
  import.meta.env.DEV && import.meta.env.VITE_ENABLE_DEV_MOCK_AUTH === 'true';

export function isPiBrowserRuntime() {
  return (
    typeof navigator !== 'undefined' &&
    (/PiBrowser/i.test(navigator.userAgent) ||
      (typeof window !== 'undefined' && window.self !== window.top))
  );
}

export function ensurePiSdkInitialized() {
  if (typeof window === 'undefined' || !window.Pi || typeof window.Pi.init !== 'function') {
    return false;
  }
  window.Pi.init({
    version: '2.0',
    sandbox: import.meta.env.VITE_PI_SANDBOX === 'true',
  });
  return true;
}

async function handleIncompletePaymentFound(payment) {
  if (!payment?.identifier || !payment?.transaction?.txid) {
    return;
  }
  try {
    await completePiPayment({
      payment_id: payment.identifier,
      txid: payment.transaction.txid,
    });
  } catch {
    // Ignore already-completed or unapproved incomplete payments cleanly
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [organizations, setOrganizations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const refreshSession = useCallback(async ({ silent = false } = {}) => {
    if (!silent) {
      setLoading(true);
    }
    setError(null);
    try {
      const data = await fetchMe();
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
    if (isPiBrowserRuntime()) {
      ensurePiSdkInitialized();
    }
    refreshSession();
  }, [refreshSession]);

  const signInWithPi = useCallback(async () => {
    setError(null);
    if (!window.Pi || typeof window.Pi.authenticate !== 'function') {
      const msg = 'Pi Browser SDK is unavailable. Open this app inside Pi Browser.';
      setError(msg);
      throw new Error(msg);
    }
    try {
      ensurePiSdkInitialized();
      const authResult = await window.Pi.authenticate(
        ['username', 'payments'],
        handleIncompletePaymentFound,
      );
      const data = await loginWithPi(authResult.accessToken);
      setUser(data.user);
      await refreshSession();
      return data.user;
    } catch (err) {
      setError(err.message || 'Pi authentication failed.');
      throw err;
    }
  }, [refreshSession]);

  const signInDevMock = useCallback(
    async (piUid, piUsername) => {
      if (!DEV_MOCK_ENABLED) {
        throw new Error('Development mock sign-in is disabled.');
      }
      setError(null);
      try {
        const data = await loginDevMock(piUid, piUsername);
        setUser(data.user);
        await refreshSession();
        return data.user;
      } catch (err) {
        setError(err.message || 'Mock sign-in failed.');
        throw err;
      }
    },
    [refreshSession],
  );

  const signOut = useCallback(async () => {
    try {
      await logout();
    } catch {
      // Ignore abort/network errors during rapid client navigation
    } finally {
      setUser(null);
      setOrganizations([]);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        organizations,
        loading,
        error,
        devMockEnabled: DEV_MOCK_ENABLED,
        signInWithPi,
        signInDevMock,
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
