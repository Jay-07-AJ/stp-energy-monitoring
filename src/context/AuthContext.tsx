import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api } from "../services/api";

type User = { username: string; role: string };
type AuthValue = {
  user: User | null;
  ready: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const token = localStorage.getItem("stp_token");
    if (!token) {
      setReady(true);
      return;
    }
    api.get("/api/auth/me").then((response) => setUser(response.data)).catch(() => localStorage.removeItem("stp_token")).finally(() => setReady(true));
  }, []);

  const value = useMemo<AuthValue>(() => ({
    user,
    ready,
    async login(username, password) {
      const response = await api.post("/api/auth/login", { username, password });
      localStorage.setItem("stp_token", response.data.access_token);
      setUser({ username: response.data.username, role: response.data.role });
    },
    async logout() {
      try { await api.post("/api/auth/logout"); } catch { /* session already gone */ }
      localStorage.removeItem("stp_token");
      setUser(null);
    },
  }), [user, ready]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider missing");
  return value;
}
