import React from 'react';
import { OIDCProvider } from './OIDCProvider';
import { CognitoProvider, type CognitoAuthConfig } from './CognitoProvider';

export interface AuthProps {
  enabled?: boolean;
  /** Which OIDC provider to use. Defaults to 'entraid'. */
  provider?: 'entraid' | 'cognito';
  oidc?: {
    authority: string;
    client_id: string;
    callbackPath?: string;
    scope?: string;
    audience?: string;
  };
  cognito?: {
    region: string;
    userPoolId: string;
    clientId: string;
    /** Cognito hosted UI domain (without https://), e.g. "myapp.auth.eu-west-1.amazoncognito.com" */
    domain: string;
    redirectSignIn?: string;
    redirectSignOut?: string;
    scope?: string;
    identityPoolId?: string;
  };
}

interface AuthProviderProps {
  config?: AuthProps;
  children: React.ReactNode;
}

export const AuthProvider: React.FC<AuthProviderProps> = ({ 
  config, 
  children 
}) => {
  // Auth disabled or not configured
  if (!config?.enabled) {
    return <>{children}</>;
  }

  // Cognito provider
  if (config.provider === 'cognito' && config.cognito) {
    const cognitoConfig: CognitoAuthConfig = {
      region: config.cognito.region,
      userPoolId: config.cognito.userPoolId,
      clientId: config.cognito.clientId,
      domain: config.cognito.domain,
      redirectSignIn: config.cognito.redirectSignIn ?? `${globalThis.location.origin}/auth/success`,
      redirectSignOut: config.cognito.redirectSignOut ?? globalThis.location.origin,
      scope: config.cognito.scope || 'openid profile email',
      identityPoolId: config.cognito.identityPoolId,
    };
    return (
      <CognitoProvider config={cognitoConfig}>
        {children}
      </CognitoProvider>
    );
  }

  // EntraID / generic OIDC provider (default)
  if (config.oidc) {
    const oidcConfig = {
      type: 'oidc' as const,
      oidc: {
        enabled: true,
        authority: config.oidc.authority,
        clientId: config.oidc.client_id,
        redirectUri: `${globalThis.location.origin}${config.oidc.callbackPath || '/callback'}`,
        scope: config.oidc.scope || 'openid profile email',
        audience: config.oidc.audience
      }
    };
    return (
      <OIDCProvider config={oidcConfig}>
        {children}
      </OIDCProvider>
    );
  }

  return <>{children}</>;
};
