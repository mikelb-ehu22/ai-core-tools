import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { apiService } from '../services/api';
import { useApiMutation } from '../hooks/useApiMutation';
import { MESSAGES, errorMessage } from '../constants/messages';

interface RepositoryFormData {
  name: string;
  embedding_service_id?: number;
  vector_db_type: string;
  bedrock_kb_id?: string;
  bedrock_s3_bucket?: string;
  bedrock_s3_prefix?: string;
  bedrock_datasource_id?: string;
  transcription_service_id?: number;
  video_ai_service_id?: number;
}

interface EmbeddingService {
  service_id: number;
  name: string;
  provider?: string;
  model_name?: string;
  is_system?: boolean;
}

interface VectorDbOption {
  code: string;
  label: string;
}

interface AIService {
  service_id: number;
  name: string;
  supports_video?: boolean;
}

const RepositoryFormPage: React.FC = () => {
  const { appId, repositoryId } = useParams<{ appId: string; repositoryId: string }>();
  const navigate = useNavigate();
  const mutate = useApiMutation();
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [embeddingServices, setEmbeddingServices] = useState<EmbeddingService[]>([]);
  const [aiServices, setAiServices] = useState<AIService[]>([]);
  const [vectorDbOptions, setVectorDbOptions] = useState<VectorDbOption[]>([]);
  const [formData, setFormData] = useState<RepositoryFormData>({
    name: '',
    embedding_service_id: undefined,
    vector_db_type: 'PGVECTOR',
    bedrock_kb_id: undefined,
    bedrock_s3_bucket: undefined,
    bedrock_s3_prefix: undefined,
    bedrock_datasource_id: undefined,
    transcription_service_id: undefined,
    video_ai_service_id: undefined,
  });

  const isNewRepository = repositoryId === '0';

  useEffect(() => {
    if (!appId || repositoryId === undefined) {
      return;
    }

    const appIdNumber = Number.parseInt(appId, 10);
    const repositoryIdNumber = Number.parseInt(repositoryId, 10);

    if (Number.isNaN(appIdNumber) || Number.isNaN(repositoryIdNumber)) {
      return;
    }

    const fetchRepository = async () => {
      try {
        setLoading(true);
        setError(null);

        const repository = await apiService.getRepository(appIdNumber, repositoryIdNumber);
        const embeddingServiceList: EmbeddingService[] = repository.embedding_services ?? [];
        const availableVectorDbOptions: VectorDbOption[] = repository.vector_db_options ?? [];

        let servicesToUse = embeddingServiceList;
        if (servicesToUse.length === 0) {
          try {
            servicesToUse = await apiService.getEmbeddingServices(appIdNumber);
          } catch (serviceErr) {
            console.error('Error loading embedding services:', serviceErr);
          }
        }

        setEmbeddingServices(servicesToUse);
        setVectorDbOptions(availableVectorDbOptions);
        setAiServices(repository.ai_services ?? []);

        const normalizedVectorDbType = (repository.vector_db_type || 'PGVECTOR').toUpperCase();
        const resolvedVectorDbType = availableVectorDbOptions.some((option) => option.code === normalizedVectorDbType)
          ? normalizedVectorDbType
          : (availableVectorDbOptions[0]?.code || 'PGVECTOR');

        const nextEmbeddingServiceId = repository.embedding_service_id
          ?? (isNewRepository && servicesToUse.length === 1 ? servicesToUse[0].service_id : undefined);

        setFormData({
          name: repository.name ?? '',
          embedding_service_id: nextEmbeddingServiceId,
          vector_db_type: resolvedVectorDbType,
          bedrock_kb_id: (repository as Record<string, unknown>).bedrock_kb_id as string | undefined,
          bedrock_s3_bucket: (repository as Record<string, unknown>).bedrock_s3_bucket as string | undefined,
          bedrock_s3_prefix: (repository as Record<string, unknown>).bedrock_s3_prefix as string | undefined,
          bedrock_datasource_id: (repository as Record<string, unknown>).bedrock_datasource_id as string | undefined,
          transcription_service_id: repository.transcription_service_id ?? undefined,
          video_ai_service_id: repository.video_ai_service_id ?? undefined,
        });
      } catch (err) {
        console.error('Error loading repository:', err);
        setError('Failed to load repository');
      } finally {
        setLoading(false);
      }
    };

    void fetchRepository();
  }, [appId, repositoryId]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!appId) {
      setError('Invalid application context');
      return;
    }

    const appIdNumber = Number.parseInt(appId, 10);
    if (Number.isNaN(appIdNumber)) {
      setError('Invalid application context');
      return;
    }

    const trimmedName = formData.name.trim();
    if (!trimmedName) {
      setError('Repository name is required');
      return;
    }

    if (isNewRepository && !formData.vector_db_type) {
      setError('Vector database selection is required');
      return;
    }

    if (isNewRepository && !formData.embedding_service_id) {
      setError('Embedding service is required for new repositories');
      return;
    }

    if (isNewRepository && formData.vector_db_type === 'BEDROCK_KB') {
      if (!formData.bedrock_kb_id?.trim()) {
        setError('Knowledge Base ID is required for AWS Bedrock KB repositories');
        return;
      }
      if (!formData.bedrock_s3_bucket?.trim()) {
        setError('S3 Bucket is required for AWS Bedrock KB repositories');
        return;
      }
    }

    const normalizedVectorDbType = formData.vector_db_type.toUpperCase();
    const repositoryIdNumber = repositoryId ? Number.parseInt(repositoryId, 10) : 0;
    if (!isNewRepository && Number.isNaN(repositoryIdNumber)) {
      setError('Invalid repository context');
      return;
    }

    const payload = {
      name: trimmedName,
      embedding_service_id: formData.embedding_service_id,
      vector_db_type: normalizedVectorDbType,
      ...(isNewRepository && normalizedVectorDbType === 'BEDROCK_KB' && {
        bedrock_kb_id: formData.bedrock_kb_id?.trim() || undefined,
        bedrock_s3_bucket: formData.bedrock_s3_bucket?.trim() || undefined,
        bedrock_s3_prefix: formData.bedrock_s3_prefix?.trim() || undefined,
        bedrock_datasource_id: formData.bedrock_datasource_id?.trim() || undefined,
      }),
      transcription_service_id: formData.transcription_service_id,
      video_ai_service_id: formData.video_ai_service_id,
    };

    setError(null);
    setSaving(true);
    const result = await mutate(
      () =>
        isNewRepository
          ? apiService.createRepository(appIdNumber, payload)
          : apiService.updateRepository(appIdNumber, repositoryIdNumber, payload),
      {
        loading: isNewRepository
          ? MESSAGES.CREATING('repository')
          : MESSAGES.UPDATING('repository'),
        success: isNewRepository
          ? MESSAGES.CREATED('repository')
          : MESSAGES.UPDATED('repository'),
        error: (err) => errorMessage(err, MESSAGES.SAVE_FAILED('repository')),
      },
    );
    setSaving(false);

    if (result !== undefined) {
      navigate(`/apps/${appId}/repositories`);
    }
  };

  const handleCancel = () => {
    navigate(`/apps/${appId}/repositories`);
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">
          {isNewRepository ? 'Create Repository' : 'Edit Repository'}
        </h1>
        <p className="text-gray-600 mt-2">
          {isNewRepository 
            ? 'Create a new repository to organize your documents. A silo will be automatically created for vector search.' 
            : 'Update repository settings and configuration'
          }
        </p>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mb-6">
          {error}
        </div>
      )}

      {/* Form */}
      <div className="bg-white border border-gray-200 rounded-lg p-6 max-w-2xl">
        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Repository Name */}
          <div>
            <label htmlFor="name" className="block text-sm font-medium text-gray-700 mb-2">
              Repository Name
            </label>
            <input
              type="text"
              id="name"
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              placeholder="Enter repository name"
              required
            />
            <p className="text-sm text-gray-500 mt-1">
              Choose a descriptive name for your repository
            </p>
          </div>

          {/* Vector Database */}
          <div>
            <label htmlFor="vector_db_type" className="block text-sm font-medium text-gray-700 mb-2">
              Vector Database <span className="text-red-500">*</span>
            </label>
            <select
              id="vector_db_type"
              value={formData.vector_db_type}
              onChange={(e) =>
                setFormData({
                  ...formData,
                  vector_db_type: e.target.value.toUpperCase(),
                })
              }
              className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:bg-gray-100 disabled:cursor-not-allowed"
              required={isNewRepository}
              disabled={!isNewRepository}
            >
              {vectorDbOptions.length === 0
                ? (
                  <option value={formData.vector_db_type}>{formData.vector_db_type}</option>
                ) : (
                  vectorDbOptions.map((option) => (
                    <option key={option.code} value={option.code}>
                      {option.label}
                    </option>
                  ))
                )}
            </select>
            {isNewRepository ? (
              <p className="text-sm text-gray-500 mt-1">
                Select where embeddings for this repository will be stored.
              </p>
            ) : (
              <p className="text-sm text-amber-600 mt-1">
                The vector database cannot be changed after a repository is created.
              </p>
            )}
          </div>

          {/* Embedding Service (only for new repositories) */}
          {isNewRepository && (
            <div>
              <label htmlFor="embedding_service_id" className="block text-sm font-medium text-gray-700 mb-2">
                {formData.vector_db_type === 'BEDROCK_KB' ? 'AWS Credentials Service' : 'Embedding Service'}{' '}
                <span className="text-red-500">*</span>
              </label>
              <select
                id="embedding_service_id"
                value={formData.embedding_service_id || ''}
                onChange={(e) => setFormData({ 
                  ...formData, 
                  embedding_service_id: e.target.value ? Number.parseInt(e.target.value, 10) : undefined 
                })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              >
                <option value="">Select an embedding service</option>
                {embeddingServices.map((service) => (
                  <option key={service.service_id} value={service.service_id}>
                    {service.is_system ? '[System] ' : ''}{service.provider && service.model_name
                      ? `${service.name} (${service.provider} - ${service.model_name})`
                      : service.name}
                  </option>
                ))}
              </select>
              <p className="text-sm text-gray-500 mt-1">
                {formData.vector_db_type === 'BEDROCK_KB'
                  ? 'Select an AWS Bedrock embedding service — its credentials will be used to access S3 and Bedrock.'
                  : "This embedding service will be used for the silo that's automatically created with this repository"}
              </p>
            </div>
          )}

          {/* AWS Bedrock KB fields (only for new BEDROCK_KB repositories) */}
          {isNewRepository && formData.vector_db_type === 'BEDROCK_KB' && (
            <>
              <div className="bg-orange-50 border border-orange-200 rounded-lg p-4 text-sm text-orange-800">
                <strong>AWS Bedrock Knowledge Base</strong> — Files uploaded to this repository will be stored
                in your S3 bucket and synced to your Bedrock KB via an ingestion job. The KB must already exist
                in AWS.
              </div>

              {/* Knowledge Base ID */}
              <div>
                <label htmlFor="bedrock_kb_id" className="block text-sm font-medium text-gray-700 mb-2">
                  Knowledge Base ID <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  id="bedrock_kb_id"
                  value={formData.bedrock_kb_id || ''}
                  onChange={(e) => setFormData({ ...formData, bedrock_kb_id: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent font-mono"
                  placeholder="e.g. ABCDEF1234"
                  required
                />
                <p className="text-sm text-gray-500 mt-1">
                  The Bedrock Knowledge Base ID from the AWS Console.
                </p>
              </div>

              {/* S3 Bucket */}
              <div>
                <label htmlFor="bedrock_s3_bucket" className="block text-sm font-medium text-gray-700 mb-2">
                  S3 Bucket <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  id="bedrock_s3_bucket"
                  value={formData.bedrock_s3_bucket || ''}
                  onChange={(e) => setFormData({ ...formData, bedrock_s3_bucket: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent font-mono"
                  placeholder="my-kb-bucket"
                  required
                />
                <p className="text-sm text-gray-500 mt-1">
                  S3 bucket linked to the KB data source — uploaded files will be stored here.
                </p>
              </div>

              {/* S3 Prefix (optional) */}
              <div>
                <label htmlFor="bedrock_s3_prefix" className="block text-sm font-medium text-gray-700 mb-2">
                  S3 Prefix <span className="text-gray-400 font-normal">(optional)</span>
                </label>
                <input
                  type="text"
                  id="bedrock_s3_prefix"
                  value={formData.bedrock_s3_prefix || ''}
                  onChange={(e) => setFormData({ ...formData, bedrock_s3_prefix: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent font-mono"
                  placeholder="kb-docs/project-a"
                />
                <p className="text-sm text-gray-500 mt-1">
                  Optional folder prefix within the bucket (e.g. <code>kb-docs/project-a</code>).
                </p>
              </div>

              {/* Data Source ID (optional but needed for ingestion trigger) */}
              <div>
                <label htmlFor="bedrock_datasource_id" className="block text-sm font-medium text-gray-700 mb-2">
                  Data Source ID <span className="text-gray-400 font-normal">(optional)</span>
                </label>
                <input
                  type="text"
                  id="bedrock_datasource_id"
                  value={formData.bedrock_datasource_id || ''}
                  onChange={(e) => setFormData({ ...formData, bedrock_datasource_id: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent font-mono"
                  placeholder="e.g. DATASRC1234"
                />
                <p className="text-sm text-gray-500 mt-1">
                  The S3 data source ID inside your KB. If provided, an ingestion job is triggered
                  automatically on each file upload.
                </p>
              </div>
            </>
          )}

          {/* Transcription Service */}
          {aiServices.length > 0 && (
            <div>
              <label htmlFor="transcription_service_id" className="block text-sm font-medium text-gray-700 mb-2">
                Transcription Service (Whisper)
              </label>
              <select
                id="transcription_service_id"
                value={formData.transcription_service_id || ''}
                onChange={(e) => setFormData({
                  ...formData,
                  transcription_service_id: e.target.value ? parseInt(e.target.value, 10) : undefined,
                })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              >
                <option value="">None (no transcription analysis) </option>
                {aiServices.map((service) => (
                  <option key={service.service_id} value={service.service_id}>
                    {service.name}
                  </option>
                ))}
              </select>
              <p className="text-sm text-gray-500 mt-1">
                Transcription service used for all media uploads in this repository.
              </p>
            </div>
          )}

          {/* Video AI Service */}
          {aiServices.filter(s => s.supports_video).length > 0 && (
            <div>
              <label htmlFor="video_ai_service_id" className="block text-sm font-medium text-gray-700 mb-2">
                Video Analysis Service (Gemini)
              </label>
              <select
                id="video_ai_service_id"
                value={formData.video_ai_service_id || ''}
                onChange={(e) => setFormData({
                  ...formData,
                  video_ai_service_id: e.target.value ? parseInt(e.target.value, 10) : undefined,
                })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
              >
                <option value="">None (no visual analysis)</option>
                {aiServices.filter(s => s.supports_video).map((service) => (
                  <option key={service.service_id} value={service.service_id}>
                    {service.name}
                  </option>
                ))}
              </select>
              <p className="text-sm text-gray-500 mt-1">
                When set, media uploaded in multimodal mode will use this service for visual frame analysis.
              </p>
            </div>
          )}

          {/* Action Buttons */}
          <div className="flex justify-end gap-3 pt-6 border-t border-gray-200">
            <button
              type="button"
              onClick={handleCancel}
              className="px-4 py-2 text-gray-700 bg-gray-100 hover:bg-gray-200 rounded-lg transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
            >
              {saving && (
                <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white"></div>
              )}
              {isNewRepository ? 'Create Repository' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default RepositoryFormPage;