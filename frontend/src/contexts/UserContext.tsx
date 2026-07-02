import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';
import type { ReactNode } from 'react';
import { authService } from '../services/auth';
import { OIDCContext } from '../auth/OIDCProvider';
import { CognitoContext } from '../auth/CognitoProvider';
import { configService } from '../core/ConfigService';

export interface User {
  user_id: number;
  email: string;
  name?: string;
  is_authenticated: boolean;
  is_admin?: boolean;
  is_omniadmin?: boolean;
  platform_role?: 'viewer' | 'editor' | 'admin';
  /** True for editors and admins; false for viewers */
  is_editor?: boolean;
}

interface UserContextType {
  user: User | null;
  loading: boolean;
  setUser: (user: User | null) => void;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const UserContext = createContext<UserContextType | undefined>(undefined);

export const useUser = () => {
  const context = useContext(UserContext);
  if (context === undefined) {
    throw new Error('useUser must be used within a UserProvider');
  }
  return context;
};

interface UserProviderProps {
  children: ReactNode;
}

async function fetchUserFromBackend(
  bearerToken: string | null,
): Promise<User | null> {
  const baseUrl = configService.getApiBaseUrl();
  const headers: Record<string, string> = {};

  if (bearerToken) {
    headers['Authorization'] = `Bearer ${bearerToken}`;
  }

  try {
    const response = await fetch(`${baseUrl}/internal/me`, {
      credentials: 'include',
      headers,
    });

    if (!response.ok) return null;

    const userData: {
      user_id: number;
      email: string;
      name?: string;
      is_admin?: boolean;
      is_omniadmin?: boolean;
      platform_role?: 'viewer' | 'editor' | 'admin';
    } = await response.json();

    return {
      user_id: userData.user_id,
      email: userData.email,
      name: userData.name,
      is_authenticated: true,
      is_admin: userData.is_admin ?? userData.is_omniadmin ?? false,
      is_omniadmin: userData.is_omniadmin ?? false,
      platform_role: userData.platform_role,
      is_editor: (userData.is_admin ?? false) || userData.platform_role !== 'viewer',
    };
  } catch {
    return null;
  }
}

export const UserProvider: React.FC<UserProviderProps> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const oidcContext = useContext(OIDCContext);
  const cognitoContext = useContext(CognitoContext);

  // Resolve the bearer token and loading state regardless of provider.
  // Priority: EntraID OIDC → Cognito → LOCAL (cookie, no bearer).
  const bearerToken: string | null = oidcContext?.user?.id_token
    ?? (cognitoContext?.isAuthenticated ? authService.getOIDCToken() : null)
    ?? null;

  const providerLoading: boolean =
    oidcContext?.loading ?? cognitoContext?.loading ?? false;

  const refreshUser = useCallback(async () => {
    try {
      const resolved = await fetchUserFromBackend(bearerToken);

      if (resolved) {
        setUser(resolved);
        return;
      }

      // Backend unreachable and we have an EntraID profile — fall back.
      if (oidcContext?.user) {
        const oidcUser = oidcContext.user;
        setUser({
          user_id: 0,
          email: (oidcUser.profile as Record<string, string>)?.email ?? '',
          name: (oidcUser.profile as Record<string, string>)?.name
            ?? (oidcUser.profile as Record<string, string>)?.preferred_username,
          is_authenticated: true,
          is_admin: false,
          is_omniadmin: false,
          platform_role: 'viewer',
          is_editor: false,
        });
      } else {
        setUser(null);
      }
    } catch {
      setUser(null);
    }
  }, [bearerToken, oidcContext?.user]);

  const logout = useCallback(async () => {
    if (oidcContext?.user) {
      await oidcContext.logout();
    } else if (cognitoContext) {
      await cognitoContext.logout();
    } else {
      await authService.logout();
    }
    setUser(null);
  }, [oidcContext?.user, oidcContext?.logout, cognitoContext]);

  useEffect(() => {
    const initializeUser = async () => {
      try {
        const resolved = await fetchUserFromBackend(bearerToken);

        if (resolved) {
          setUser(resolved);
          setLoading(false);
          return;
        }

        // Backend unreachable and we have an EntraID profile — fall back.
        if (oidcContext?.user) {
          const oidcUser = oidcContext.user;
          setUser({
            user_id: 0,
            email: (oidcUser.profile as Record<string, string>)?.email ?? '',
            name: (oidcUser.profile as Record<string, string>)?.name
              ?? (oidcUser.profile as Record<string, string>)?.preferred_username,
            is_authenticated: true,
            is_admin: false,
            is_omniadmin: false,
            platform_role: 'viewer',
            is_editor: false,
          });
        } else {
          setUser(null);
        }
      } catch {
        setUser(null);
      } finally {
        setLoading(false);
      }
    };

    if (!providerLoading) {
      initializeUser();
    }
  // Re-run when the provider finishes loading or the token changes.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [providerLoading, bearerToken]);

  // Mirrors provider loading to prevent auth-flash during callback or silent-renew.
  useEffect(() => {
    if (oidcContext || cognitoContext) {
      setLoading(providerLoading);
    }
  }, [providerLoading, oidcContext, cognitoContext]);

  const value: UserContextType = useMemo(
    () => ({
      user,
      loading,
      setUser,
      logout,
      refreshUser,
    }),
    [user, loading, logout, refreshUser],
  );

  return <UserContext.Provider value={value}>{children}</UserContext.Provider>;
};
