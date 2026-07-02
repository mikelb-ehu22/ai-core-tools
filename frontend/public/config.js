// Runtime configuration placeholder
// This file will be replaced by the actual configuration at container startup.
// In local terminal development Vite ignores these empty strings and falls back
// to the .env values (getConfig() uses ||, so an empty string falls through).
window.__RUNTIME_CONFIG__ = {
  VITE_API_BASE_URL: "",
  // Authentication provider: ENTRAID (Microsoft) or COGNITO (Amazon)
  VITE_AUTH_PROVIDER: "",
  VITE_OIDC_ENABLED: "",
  // EntraID / generic OIDC
  VITE_OIDC_AUTHORITY: "",
  VITE_OIDC_CLIENT_ID: "",
  VITE_OIDC_REDIRECT_URI: "",
  VITE_OIDC_SCOPE: "",
  VITE_OIDC_AUDIENCE: "",
  // Amazon Cognito
  VITE_COGNITO_REGION: "",
  VITE_COGNITO_USER_POOL_ID: "",
  VITE_COGNITO_CLIENT_ID: "",
  VITE_COGNITO_DOMAIN: "",
  VITE_COGNITO_REDIRECT_URI: "",
  VITE_COGNITO_SIGN_OUT_URI: "",
  VITE_COGNITO_SCOPE: ""
};
