import axios from "axios";

const TOKEN_KEY = "careergpt_token";
let memoryToken = null;

export function getToken() {
  if (memoryToken) return memoryToken;
  try {
    const stored = window.localStorage.getItem(TOKEN_KEY);
    if (stored) {
      memoryToken = stored;
      return stored;
    }
  } catch {
    // Ignore storage errors in restricted environments.
  }
  return null;
}

export function setToken(token) {
  memoryToken = token || null;
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
}

const rawApiUrl = (import.meta.env.VITE_API_URL ?? "").trim();
export const API_BASE =
  rawApiUrl === "/"
    ? ""
    : rawApiUrl || (import.meta.env.DEV ? "http://localhost:5000" : "");

const apiClient = axios.create({
  baseURL: API_BASE,
  timeout: 15000,
});

apiClient.interceptors.request.use((config) => {
  const token = getToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const reqUrl = error?.config?.url || "";
    const isAuthAttempt = reqUrl.includes("/api/auth/login") || reqUrl.includes("/api/auth/register");
    if (status === 401 && !isAuthAttempt) {
      setToken(null);
      if (window.location.pathname !== "/login") {
        window.location.assign("/login");
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error) {
  const apiErr = error?.response?.data?.error;
  if (apiErr) {
    return {
      code: apiErr.code || "ERROR",
      message: apiErr.message || "Request failed.",
      fields: apiErr.fields || {},
    };
  }
  return {
    code: "NETWORK_ERROR",
    message: error?.message || "Unable to reach server.",
    fields: {},
  };
}

export default apiClient;
