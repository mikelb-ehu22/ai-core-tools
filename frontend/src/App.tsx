/*
 * IA-Core-Tools - AI Toolbox Platform
 * Copyright (C) 2024 LKS Next
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */

import { ExtensibleBaseApp } from './core/ExtensibleBaseApp';
import { baseTheme } from './themes/baseTheme';
import type { LibraryConfig } from './core/types';

// Get runtime configuration injected by container at startup
// Falls back to build-time environment variables for local development
const runtimeConfig = (globalThis as unknown as { __RUNTIME_CONFIG__?: Record<string, string> }).__RUNTIME_CONFIG__;

const getConfig = (key: string, fallback: string = ''): string => {
  // Uses || (not ??) so an empty placeholder value falls through. The dev
  // public/config.js ships VITE_API_BASE_URL:"" and is served as-is by Vite in
  // local dev; with ?? that "" resolved to an empty base URL and requests hit the
  // Vite dev server instead of the backend. Real deployments (Docker, k8s) inject
  // an absolute, non-empty URL, so this only affects the empty-placeholder case.
  return runtimeConfig?.[key] || import.meta.env[key] || fallback;
};

const _authProvider = getConfig('VITE_AUTH_PROVIDER', 'entraid').toLowerCase() as 'entraid' | 'cognito';

const demoConfig: LibraryConfig = {
  name: 'Mattin AI',
  logo: '/mattin-small.png',
  favicon: '/favicon.ico',
  
  themeProps: {
    defaultTheme: 'base',
    customThemes: {
      'base': baseTheme
    },
    showThemeSelector: false
  },
  
  headerProps: {
    title: 'Mattin AI'
  },
  
  footerProps: {
    copyright: '© 2024 Mattin AI',
    showVersion: true
  },
  
  authProps: {
    enabled: getConfig('VITE_OIDC_ENABLED') === 'true',
    provider: _authProvider,
    oidc: _authProvider !== 'cognito' ? {
      authority: getConfig('VITE_OIDC_AUTHORITY'),
      client_id: getConfig('VITE_OIDC_CLIENT_ID'),
      callbackPath: '/auth/success',
      scope: getConfig('VITE_OIDC_SCOPE', 'openid profile email'),
      audience: getConfig('VITE_OIDC_AUDIENCE'),
    } : undefined,
    cognito: _authProvider === 'cognito' ? {
      region: getConfig('VITE_COGNITO_REGION'),
      userPoolId: getConfig('VITE_COGNITO_USER_POOL_ID'),
      clientId: getConfig('VITE_COGNITO_CLIENT_ID'),
      domain: getConfig('VITE_COGNITO_DOMAIN'),
      redirectSignIn: getConfig('VITE_COGNITO_REDIRECT_URI', `${globalThis.location?.origin ?? 'http://localhost:5173'}/auth/success`),
      redirectSignOut: getConfig('VITE_COGNITO_SIGN_OUT_URI', globalThis.location?.origin ?? 'http://localhost:5173'),
      scope: getConfig('VITE_COGNITO_SCOPE', 'openid profile email'),
      identityPoolId: getConfig('VITE_COGNITO_IDENTITY_POOL_ID') || undefined,
    } : undefined,
  },
  
  apiConfig: {
    baseUrl: getConfig('VITE_API_BASE_URL', 'http://localhost:8000'),
    timeout: 30000,
    retries: 3
  },
  
  features: {
    showSidebar: true,
    showHeader: true,
    showFooter: true
  }
};

function App() {
  return (
    <ExtensibleBaseApp 
      config={demoConfig}
      extraRoutes={[]}
    />
  );
}

export default App;