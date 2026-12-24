import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import {
  clearStoredToken,
  getStoredToken,
  registerUnauthorizedHandler,
  setStoredToken,
} from '../services/api';
import {
  fetchCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
} from '../services/authService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [businesses, setBusinesses] = useState([]);
  const [selectedBusinessId, setSelectedBusinessId] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  const applyAuthenticatedUser = useCallback((userData) => {
    setUser(userData);
    const ownedBusinesses = userData?.businesses || [];
    setBusinesses(ownedBusinesses);
    setSelectedBusinessId((prevId) => {
      if (prevId && ownedBusinesses.some((biz) => biz.id === prevId)) {
        return prevId;
      }
      return ownedBusinesses[0]?.id ?? null;
    });
  }, []);

  const clearSession = useCallback(() => {
    clearStoredToken();
    setUser(null);
    setBusinesses([]);
    setSelectedBusinessId(null);
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      clearSession();
    });
  }, [clearSession]);

  const refreshProfile = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      clearSession();
      setIsLoading(false);
      return null;
    }

    try {
      const profile = await fetchCurrentUser();
      applyAuthenticatedUser(profile);
      return profile;
    } catch {
      clearSession();
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [applyAuthenticatedUser, clearSession]);

  useEffect(() => {
    refreshProfile();
  }, [refreshProfile]);

  const login = useCallback(
    async ({ email, password, rememberMe = false }) => {
      const data = await loginUser({
        email,
        password,
        remember_me: rememberMe,
      });
      setStoredToken(data.access_token, rememberMe);
      applyAuthenticatedUser(data.user);
      return data;
    },
    [applyAuthenticatedUser]
  );

  const register = useCallback(
    async ({ email, verificationToken }) => {
      const data = await registerUser({
        email,
        verification_token: verificationToken,
      });
      setStoredToken(data.access_token, true);
      applyAuthenticatedUser(data.user);
      return data;
    },
    [applyAuthenticatedUser]
  );

  const logout = useCallback(async () => {
    const token = getStoredToken();
    clearSession();
    if (token) {
      logoutUser(token).catch(() => {
        // Local session is already cleared; ignore background acknowledgment failures
      });
    }
  }, [clearSession]);

  const selectedBusiness = useMemo(
    () => businesses.find((biz) => biz.id === selectedBusinessId) || null,
    [businesses, selectedBusinessId]
  );

  const value = useMemo(
    () => ({
      user,
      businesses,
      selectedBusiness,
      selectedBusinessId,
      setSelectedBusinessId,
      isAuthenticated: Boolean(user),
      isLoading,
      login,
      register,
      logout,
      refreshProfile,
    }),
    [
      user,
      businesses,
      selectedBusiness,
      selectedBusinessId,
      isLoading,
      login,
      register,
      logout,
      refreshProfile,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
