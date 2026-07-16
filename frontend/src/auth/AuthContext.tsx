import { useContext } from 'react';
import { OIDCContext } from './OIDCProvider';
import { CognitoContext } from './CognitoProvider';
import { useUser } from '../contexts/UserContext';

export const useAuth = () => {
  const oidcContext = useContext(OIDCContext);
  const cognitoContext = useContext(CognitoContext);
  const userContext = useUser();

  // Cognito auth takes priority when configured
  if (cognitoContext) {
    return {
      user: null,
      isAuthenticated: cognitoContext.isAuthenticated,
      awsCredentials: cognitoContext.awsCredentials,
      login: cognitoContext.login,
      logout: cognitoContext.logout,
      loading: cognitoContext.loading,
    };
  }

  // Return OIDC auth if available, otherwise session auth
  if (oidcContext) {
    return {
      user: oidcContext.user,
      isAuthenticated: oidcContext.isAuthenticated,
      awsCredentials: null,
      login: oidcContext.login,
      logout: oidcContext.logout,
      loading: oidcContext.loading
    };
  }

  return {
    user: userContext.user,
    isAuthenticated: !!userContext.user,
    awsCredentials: null,
    login: async () => { /* redirect to login */ },
    logout: userContext.logout,
    loading: userContext.loading
  };
};
