import React, { createContext, useState, useEffect } from 'react';
import { Amplify } from 'aws-amplify';
import { signInWithRedirect, signOut, fetchAuthSession } from 'aws-amplify/auth';
import { Hub } from 'aws-amplify/utils';
import { authService, type AwsCredentials } from '../services/auth';

export interface CognitoAuthConfig {
  region: string;
  userPoolId: string;
  clientId: string;
  domain: string;
  redirectSignIn: string;
  redirectSignOut: string;
  scope?: string;
  identityPoolId?: string;
}

interface CognitoContextType {
  isAuthenticated: boolean;
  loading: boolean;
  awsCredentials: AwsCredentials | null;
  login: () => Promise<void>;
  logout: () => Promise<void>;
}

export const CognitoContext = createContext<CognitoContextType | undefined>(undefined);

interface CognitoProviderProps {
  config: CognitoAuthConfig;
  children: React.ReactNode;
}

export const CognitoProvider: React.FC<CognitoProviderProps> = ({ config, children }) => {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [awsCredentials, setAwsCredentials] = useState<AwsCredentials | null>(null);

  useEffect(() => {
    const scopes = (config.scope || 'openid profile email').split(' ').filter(Boolean);

    const cognitoAuthConfig = {
      userPoolId: config.userPoolId,
      userPoolClientId: config.clientId,
      loginWith: {
        oauth: {
          domain: config.domain,
          scopes,
          redirectSignIn: [config.redirectSignIn],
          redirectSignOut: [config.redirectSignOut],
          responseType: 'code' as const,
        },
      },
      ...(config.identityPoolId ? { identityPoolId: config.identityPoolId } : {}),
    };

    const amplifyConfig = {
      Auth: {
        Cognito: cognitoAuthConfig,
      },
    } as Parameters<typeof Amplify.configure>[0];

    Amplify.configure(amplifyConfig);

    let loadingResolved = false;
    const resolveLoading = () => {
      if (!loadingResolved) {
        loadingResolved = true;
        setLoading(false);
      }
    };

    const refreshSession = async (): Promise<boolean> => {
      try {
        const session = await fetchAuthSession();
        const idToken = session.tokens?.idToken?.toString();
        const credentials = session.credentials;

        if (credentials?.accessKeyId && credentials?.secretAccessKey && credentials?.sessionToken) {
          const nextCredentials: AwsCredentials = {
            accessKeyId: credentials.accessKeyId,
            secretAccessKey: credentials.secretAccessKey,
            sessionToken: credentials.sessionToken,
            expiration: credentials.expiration,
          };
          authService.setAWSCredentials(nextCredentials);
          setAwsCredentials(nextCredentials);
        } else {
          authService.setAWSCredentials(null);
          setAwsCredentials(null);
        }

        if (idToken) {
          authService.setRawToken(idToken);
          setIsAuthenticated(true);
          return true;
        }
        return false;
      } catch {
        authService.setAWSCredentials(null);
        setAwsCredentials(null);
        return false;
      }
    };

    // Listen for auth events from Amplify (covers OAuth redirect callbacks
    // and token refresh).
    const unsubscribe = Hub.listen('auth', async ({ payload }) => {
      switch (payload.event) {
        case 'signInWithRedirect':
          // Amplify exchanged the auth code for tokens — update state.
          await refreshSession();
          resolveLoading();
          break;
        case 'signInWithRedirect_failure':
          console.error('Cognito redirect sign-in failed:', payload.data);
          authService.clearAuth();
          setIsAuthenticated(false);
          resolveLoading();
          break;
        case 'signedOut':
          authService.clearAuth();
          setIsAuthenticated(false);
          break;
        case 'tokenRefresh':
          await refreshSession();
          break;
        case 'tokenRefresh_failure':
          authService.clearAuth();
          setIsAuthenticated(false);
          break;
      }
    });

    // On mount, check whether we already have an active session (covers
    // page reloads after a prior login) OR whether Amplify is processing a
    // redirect callback right now (in which case the Hub event fires and
    // resolves loading).
    const isOAuthCallback =
      globalThis.location.search.includes('code=') &&
      globalThis.location.search.includes('state=');

    refreshSession().then((found) => {
      if (found || !isOAuthCallback) {
        // Session exists, or we are not on a callback page — we are done.
        resolveLoading();
      }
      // If on a callback page and no session yet, Amplify is mid-exchange.
      // The Hub 'signInWithRedirect' event will resolve loading when ready.
    });

    return () => unsubscribe();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const login = async () => {
    await signInWithRedirect();
  };

  const logout = async () => {
    await signOut({ global: false });
    authService.clearAuth();
    setIsAuthenticated(false);
  };

  return (
    <CognitoContext.Provider value={{ isAuthenticated, loading, awsCredentials, login, logout }}>
      {children}
    </CognitoContext.Provider>
  );
};
