import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchMe, loginUser, registerUser } from "../api/auth";
import { getToken, setToken } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [profile, setProfile] = useState(null);
  const [onboardingDone, setOnboardingDone] = useState(false);
  const [loading, setLoading] = useState(true);

  const refreshMe = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setProfile(null);
      setOnboardingDone(false);
      setLoading(false);
      return null;
    }
    try {
      const data = await fetchMe();
      setUser(data.user);
      setProfile(data.profile);
      setOnboardingDone(Boolean(data.onboarding_done));
      return data;
    } catch {
      setUser(null);
      setProfile(null);
      setOnboardingDone(false);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMe();
  }, [refreshMe]);

  const login = async (credentials) => {
    const data = await loginUser(credentials);
    setToken(data.token);
    return refreshMe();
  };

  const register = async (payload) => {
    const data = await registerUser(payload);
    setToken(data.token);
    return refreshMe();
  };

  const logout = () => {
    setToken(null);
    setUser(null);
    setProfile(null);
    setOnboardingDone(false);
  };

  const applyProfile = (nextProfile, isDone) => {
    setProfile(nextProfile);
    setOnboardingDone(Boolean(isDone));
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        profile,
        onboardingDone,
        loading,
        login,
        register,
        logout,
        refreshMe,
        applyProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
