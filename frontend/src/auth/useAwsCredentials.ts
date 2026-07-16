import { useContext } from 'react';
import { CognitoContext } from './CognitoProvider';
import type { AwsCredentials } from '../services/auth';

/**
 * Returns the current AWS temporary credentials obtained from Cognito
 * Identity Pool, or null when:
 *   - Identity Pool is not configured (no `identityPoolId` in CognitoAuthConfig)
 *   - The user is not authenticated yet
 *   - Cognito auth is not in use (EntraID / LOCAL modes)
 *
 * Usage:
 * ```tsx
 * const credentials = useAwsCredentials();
 * if (credentials) {
 *   // use credentials.accessKeyId / secretAccessKey / sessionToken
 * }
 * ```
 */
export function useAwsCredentials(): AwsCredentials | null {
  const cognitoContext = useContext(CognitoContext);
  return cognitoContext?.awsCredentials ?? null;
}
