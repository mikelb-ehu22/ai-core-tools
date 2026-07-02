#!/bin/sh
# ============================================================================
# MATTIN AI - Runtime Configuration Generator
# ============================================================================
# Este script genera la configuración de runtime para el frontend
# Se ejecuta al iniciar el contenedor de Docker (antes de Nginx)
# ============================================================================

set -e

CONFIG_FILE="/usr/share/nginx/html/config.js"

echo "=========================================="
echo "Generating runtime configuration..."
echo "=========================================="

# Generar archivo de configuración
cat > "$CONFIG_FILE" <<EOF
// Auto-generated runtime configuration
// Generated at: $(date -u +"%Y-%m-%dT%H:%M:%SZ")
window.__RUNTIME_CONFIG__ = {
  VITE_API_BASE_URL: "${VITE_API_BASE_URL:-http://localhost:8000}",
  VITE_AUTH_PROVIDER: "${VITE_AUTH_PROVIDER:-}",
  VITE_OIDC_ENABLED: "${VITE_OIDC_ENABLED:-}",
  VITE_OIDC_AUTHORITY: "${VITE_OIDC_AUTHORITY:-}",
  VITE_OIDC_CLIENT_ID: "${VITE_OIDC_CLIENT_ID:-}",
  VITE_OIDC_REDIRECT_URI: "${VITE_OIDC_REDIRECT_URI:-}",
  VITE_OIDC_SCOPE: "${VITE_OIDC_SCOPE:-}",
  VITE_OIDC_AUDIENCE: "${VITE_OIDC_AUDIENCE:-}",
  VITE_COGNITO_REGION: "${VITE_COGNITO_REGION:-}",
  VITE_COGNITO_USER_POOL_ID: "${VITE_COGNITO_USER_POOL_ID:-}",
  VITE_COGNITO_CLIENT_ID: "${VITE_COGNITO_CLIENT_ID:-}",
  VITE_COGNITO_DOMAIN: "${VITE_COGNITO_DOMAIN:-}",
  VITE_COGNITO_REDIRECT_URI: "${VITE_COGNITO_REDIRECT_URI:-}",
  VITE_COGNITO_SIGN_OUT_URI: "${VITE_COGNITO_SIGN_OUT_URI:-}",
  VITE_COGNITO_SCOPE: "${VITE_COGNITO_SCOPE:-}"
};
EOF

echo "Runtime configuration:"
echo "  - API URL: ${VITE_API_BASE_URL:-http://localhost:8000}"
echo "  - Auth Provider: ${VITE_AUTH_PROVIDER:-entraid}"
echo "  - OIDC Enabled: ${VITE_OIDC_ENABLED:-false}"

if [ "${VITE_OIDC_ENABLED:-false}" = "true" ]; then
  _provider="${VITE_AUTH_PROVIDER:-entraid}"
  if [ "$_provider" = "COGNITO" ] || [ "$_provider" = "cognito" ]; then
    echo "  - Cognito Region: ${VITE_COGNITO_REGION:-NOT SET}"
    echo "  - Cognito User Pool: ${VITE_COGNITO_USER_POOL_ID:-NOT SET}"
    echo "  - Cognito Client ID: ${VITE_COGNITO_CLIENT_ID:-NOT SET}"
    echo "  - Cognito Domain: ${VITE_COGNITO_DOMAIN:-NOT SET}"
    if [ -z "$VITE_COGNITO_REGION" ] || [ -z "$VITE_COGNITO_USER_POOL_ID" ] || [ -z "$VITE_COGNITO_CLIENT_ID" ] || [ -z "$VITE_COGNITO_DOMAIN" ]; then
      echo ""
      echo "⚠️  WARNING: Cognito is enabled but one or more required vars are not set!"
    fi
  else
    echo "  - OIDC Authority: ${VITE_OIDC_AUTHORITY:-NOT SET}"
    echo "  - OIDC Client ID: ${VITE_OIDC_CLIENT_ID:-NOT SET}"
    if [ -z "$VITE_OIDC_AUTHORITY" ] || [ -z "$VITE_OIDC_CLIENT_ID" ]; then
      echo ""
      echo "⚠️  WARNING: OIDC is enabled but VITE_OIDC_AUTHORITY or VITE_OIDC_CLIENT_ID is not set!"
      echo "    Authentication may not work correctly."
    fi
  fi
fi

echo "=========================================="
echo "Configuration saved to: $CONFIG_FILE"
echo "=========================================="
