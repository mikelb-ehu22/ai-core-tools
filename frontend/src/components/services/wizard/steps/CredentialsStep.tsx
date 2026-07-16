import { ExternalLink } from 'lucide-react';
import { FormField } from '../../../ui/FormField';
import Alert from '../../../ui/Alert';
import { getProviderDescriptor } from '../providers';
import type { ServiceWizardMode } from '../../../../types/services';
import { useAwsCredentials } from '../../../../auth/useAwsCredentials';

/** Provider-specific label for the secret field. */
const API_KEY_LABELS: Record<string, string> = {
  GoogleCloud: 'Service Account JSON',
  Bedrock: 'AWS Secret Access Key',
};

export interface CredentialsState {
  api_key: string;
  /** For Azure: endpoint URL. For GoogleCloud: GCP project id. For
   *  Ollama/Self-hosted: the host URL. Not used by providers that talk
   *  to a fixed cloud endpoint (OpenAI, Anthropic, MistralAI, Google AI Studio). */
  base_url: string;
  /** For Azure: API version. For GoogleCloud: region/location. */
  api_version: string;
  /** AWS Bedrock: Access Key ID (non-secret). */
  aws_access_key_id?: string;
  /** AWS Bedrock: region, e.g. us-east-1. */
  aws_region?: string;
  /** AWS Bedrock: STS session token from Cognito Identity Pool. */
  aws_session_token?: string;
}

interface CredentialsStepProps {
  readonly provider: string;
  readonly mode: ServiceWizardMode;
  readonly value: CredentialsState;
  readonly onChange: (next: CredentialsState) => void;
  /** True when a Cognito Identity Pool is configured. */
  readonly hasIdentityPool?: boolean;
  /** True when the user has opted to enter custom IAM credentials
   *  instead of using the Identity Pool auto-fill. */
  readonly useCustomCredentials?: boolean;
  readonly onUseCustomChange?: (value: boolean) => void;
}

function CredentialsStep({
  provider,
  mode,
  value,
  onChange,
  hasIdentityPool = false,
  useCustomCredentials = false,
  onUseCustomChange,
}: Readonly<CredentialsStepProps>) {
  const descriptor = getProviderDescriptor(provider);
  // Identity Pool credentials are refreshed automatically — keep credentials
  // state in sync so the model listing step always has fresh values.
  const awsCredentials = useAwsCredentials();
  const bedrockViaIdentityPool = hasIdentityPool && provider === 'Bedrock' && !!awsCredentials;

  if (!descriptor) {
    return (
      <Alert
        type="error"
        title="Provider not found"
        message="Go back and pick a provider before continuing."
      />
    );
  }

  const update = (patch: Partial<CredentialsState>) =>
    onChange({ ...value, ...patch });
  const manualFields = descriptor.manualFields ?? [];

  const apiKeyBaseLabel = API_KEY_LABELS[descriptor.value] ?? 'API Key';
  const apiKeyLabel = `${apiKeyBaseLabel}${
    descriptor.apiKey === 'optional' ? ' (optional)' : ''
  }`;

  let baseUrlLabel = 'Base URL';
  if (descriptor.value === 'GoogleCloud') baseUrlLabel = 'GCP Project ID';
  else if (descriptor.value === 'Azure') baseUrlLabel = 'Azure endpoint';

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold text-gray-900">
          Enter credentials for {descriptor.label}
        </h3>
        <p className="text-sm text-gray-600 mt-1">
          These credentials are used to fetch the available models. They are not
          saved until you confirm the service in the final step.
        </p>
      </div>

      {bedrockViaIdentityPool && !useCustomCredentials && (
        <Alert
          type="info"
          title="Cognito Identity Pool active"
          message="Authenticated users will receive temporary AWS credentials automatically. The fields below are optional — fill them only if you also need external access (e.g. via a Mattin API key from another application)."
        />
      )}

      {bedrockViaIdentityPool && (
        <div className="flex items-center justify-between rounded-lg border border-gray-200 bg-gray-50 px-4 py-3">
          <div>
            <p className="text-sm font-medium text-gray-800">Custom IAM credentials</p>
            <p className="text-xs text-gray-500 mt-0.5">Override Identity Pool with a static IAM user</p>
          </div>
          <button
            type="button"
            role="switch"
            aria-checked={useCustomCredentials}
            onClick={() => onUseCustomChange?.(!useCustomCredentials)}
            className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 ${
              useCustomCredentials ? 'bg-blue-600' : 'bg-gray-300'
            }`}
          >
            <span
              className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out ${
                useCustomCredentials ? 'translate-x-5' : 'translate-x-0'
              }`}
            />
          </button>
        </div>
      )}

      {mode === 'edit-model' && !bedrockViaIdentityPool && (
        <Alert
          type="info"
          message="Re-enter the API key — the masked value cannot be used to list models."
        />
      )}

      {descriptor.apiKey !== 'none' && (!bedrockViaIdentityPool || useCustomCredentials) && (
        <div>
          <FormField
            label={apiKeyLabel}
            id="api_key"
            type="password"
            value={value.api_key}
            onChange={(e) => update({ api_key: e.target.value })}
            placeholder={useCustomCredentials ? undefined : descriptor.apiKeyPlaceholder}
            helpText={descriptor.apiKeyHelp}
            required={descriptor.apiKey === 'required' && (!bedrockViaIdentityPool || useCustomCredentials)}
          />
          {descriptor.apiKeyDocUrl && (
            <a
              href={descriptor.apiKeyDocUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-1.5 inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-800"
            >
              <ExternalLink className="w-3 h-3" />
              {descriptor.value === 'GoogleCloud'
                ? 'Open Google Cloud Console'
                : `Get a ${descriptor.label} key`}
            </a>
          )}
        </div>
      )}

      {descriptor.needsBaseUrl && (
        <FormField
          label={baseUrlLabel}
          id="base_url"
          type="text"
          value={value.base_url}
          onChange={(e) => update({ base_url: e.target.value })}
          placeholder={descriptor.baseUrlPlaceholder}
          required
        />
      )}

      {manualFields.includes('api_version') && (
        <FormField
          label={descriptor.value === 'GoogleCloud' ? 'Region (location)' : 'API version'}
          id="api_version"
          type="text"
          value={value.api_version}
          onChange={(e) => update({ api_version: e.target.value })}
          placeholder={
            descriptor.value === 'GoogleCloud' ? 'europe-west1' : '2024-08-01-preview'
          }
        />
      )}

      {manualFields.includes('aws_access_key_id') && (!bedrockViaIdentityPool || useCustomCredentials) && (
        <FormField
          label="AWS Access Key ID"
          id="aws_access_key_id"
          type="text"
          value={value.aws_access_key_id ?? ''}
          onChange={(e) => update({ aws_access_key_id: e.target.value })}
          required={!bedrockViaIdentityPool || useCustomCredentials}
        />
      )}

      {manualFields.includes('aws_region') && (
        <FormField
          label="AWS Region"
          id="aws_region"
          type="text"
          value={value.aws_region ?? ''}
          onChange={(e) => update({ aws_region: e.target.value })}
          placeholder="us-east-1"
          helpText="Region where Bedrock is enabled, e.g. us-east-1 or eu-west-1."
          required
        />
      )}

      {descriptor.value === 'Bedrock' && (
        <Alert
          type="info"
          title="Model access may be required"
          message="A listed model still needs to be enabled in the AWS console (Bedrock → Model access) before it can be invoked."
        />
      )}

      {!descriptor.supportsModelListing && (
        <Alert
          type="info"
          title="Manual model entry"
          message="This provider does not expose a public model listing. The next step will ask you to type the model identifier directly."
        />
      )}
    </div>
  );
}

export default CredentialsStep;
