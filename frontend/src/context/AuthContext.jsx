import { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  fetchCurrentSession,
  loginAccount,
  logoutAccount,
  registerAccount,
} from "../services/authApi";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [session, setSession] = useState(null);
  const [isAuthLoading, setIsAuthLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    setIsAuthLoading(true);
    try {
      const data = await fetchCurrentSession();
      if (data?.authenticated && data?.user) {
        setSession(data);
        return data;
      }
      setSession(null);
      return null;
    } catch {
      setSession(null);
      return null;
    } finally {
      setIsAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = useCallback(async (credentials) => {
    const data = await loginAccount(credentials);
    setSession(data);
    return data;
  }, []);

  const register = useCallback(async (registrationPayload) => {
    const data = await registerAccount(registrationPayload);
    setSession(data);
    return data;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutAccount();
    } finally {
      setSession(null);
    }
  }, []);

  const value = {
    session,
    user: session?.user ?? null,
    providerProfile: session?.provider_profile ?? null,
    helperProfile: session?.helper_profile ?? null,
    isAuthenticated: Boolean(session?.authenticated && session?.user),
    isAuthLoading,
    login,
    register,
    logout,
    refreshSession,
    setSession,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider.");
  }
  return ctx;
}
