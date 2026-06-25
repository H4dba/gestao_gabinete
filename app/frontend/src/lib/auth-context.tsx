import React, { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { client } from './api';

export interface AreaInfo {
  id: number;
  name: string;
}

interface UserInfo {
  id: number;
  name: string;
  username: string;
  role: string;
  areas: AreaInfo[];
}

interface AuthContextType {
  user: UserInfo | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

const TOKEN_KEY = 'gabinete_token';
const USER_KEY = 'gabinete_user';

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || '';
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserInfo | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const checkAuth = async () => {
      const token = localStorage.getItem(TOKEN_KEY);
      if (token) {
        try {
          const response = await client.apiCall.invoke({
            url: '/api/v1/auth/me',
            method: 'GET',
          });
          if (response.data) {
            const data: any = response.data;
            setUser({
              id: data.id,
              name: data.name,
              username: data.username,
              role: data.role,
              areas: data.areas || [],
            });
          } else {
            localStorage.removeItem(TOKEN_KEY);
            localStorage.removeItem(USER_KEY);
          }
        } catch {
          localStorage.removeItem(TOKEN_KEY);
          localStorage.removeItem(USER_KEY);
        }
      }
      setLoading(false);
    };
    checkAuth();
  }, []);

  const login = async (username: string, password: string) => {
    const response = await client.apiCall.invoke({
      url: '/api/v1/auth/login',
      method: 'POST',
      data: { username, password },
    });
    const data: any = response.data;
    localStorage.setItem(TOKEN_KEY, data.token);
    localStorage.setItem(USER_KEY, JSON.stringify(data));
    setUser({
      id: data.id,
      name: data.name,
      username: data.username,
      role: data.role,
      areas: data.areas || [],
    });
  };

  const logout = () => {
    // Best-effort server-side session revoke
    client.apiCall.invoke({ url: '/api/v1/auth/logout', method: 'POST' }).catch(() => {});
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
