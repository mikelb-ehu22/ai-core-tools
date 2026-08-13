"""Service for uploading files to S3 and triggering AWS Bedrock Knowledge Base ingestion jobs."""

import logging

logger = logging.getLogger(__name__)


class BedrockKBIngestionService:
    """Handles S3 file management and Bedrock KB ingestion job triggering for BEDROCK_KB silos."""

    @staticmethod
    def build_s3_key(silo, filename: str) -> str:
        """Build the S3 object key for a file, respecting the silo's optional prefix."""
        prefix = (silo.bedrock_s3_prefix or '').strip('/')
        return f"{prefix}/{filename}" if prefix else filename

    @staticmethod
    def _get_boto3_kwargs(silo) -> dict:
        from tools.aws_bedrock_utils import resolve_bedrock_credentials
        creds = resolve_bedrock_credentials(silo.embedding_service)
        kwargs = {}
        for key in ('region_name', 'aws_access_key_id', 'aws_secret_access_key', 'aws_session_token'):
            if creds.get(key):
                kwargs[key] = creds[key]
        return kwargs

    @staticmethod
    def upload_file(silo, s3_key: str, file_bytes: bytes) -> None:
        """Upload a file to the silo's configured S3 bucket."""
        import boto3
        s3_client = boto3.client('s3', **BedrockKBIngestionService._get_boto3_kwargs(silo))
        s3_client.put_object(Bucket=silo.bedrock_s3_bucket, Key=s3_key, Body=file_bytes)
        logger.info("Uploaded file to s3://%s/%s", silo.bedrock_s3_bucket, s3_key)

    @staticmethod
    def delete_file(silo, s3_key: str) -> None:
        """Delete a file from the silo's configured S3 bucket."""
        import boto3
        s3_client = boto3.client('s3', **BedrockKBIngestionService._get_boto3_kwargs(silo))
        s3_client.delete_object(Bucket=silo.bedrock_s3_bucket, Key=s3_key)
        logger.info("Deleted file from s3://%s/%s", silo.bedrock_s3_bucket, s3_key)

    @staticmethod
    def start_ingestion_job(silo) -> str:
        """Start a Bedrock KB ingestion job to sync the KB with the S3 data source."""
        import boto3
        client = boto3.client('bedrock-agent', **BedrockKBIngestionService._get_boto3_kwargs(silo))
        response = client.start_ingestion_job(
            knowledgeBaseId=silo.bedrock_kb_id,
            dataSourceId=silo.bedrock_datasource_id,
        )
        job_id = response['ingestionJob']['ingestionJobId']
        logger.info(
            "Started Bedrock KB ingestion job %s for KB=%s datasource=%s",
            job_id, silo.bedrock_kb_id, silo.bedrock_datasource_id,
        )
        return job_id

    @staticmethod
    def list_s3_files(silo) -> dict:
        """Return a mapping {filename: s3_key} for every object stored under the silo's prefix.

        Filenames are the bare object names with the prefix stripped so they
        match the ``uri`` field stored in Mattin's Resource records.
        """
        import boto3
        s3_client = boto3.client('s3', **BedrockKBIngestionService._get_boto3_kwargs(silo))
        prefix = (silo.bedrock_s3_prefix or '').strip('/')
        list_prefix = f"{prefix}/" if prefix else ''

        result: dict = {}
        paginator = s3_client.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=silo.bedrock_s3_bucket, Prefix=list_prefix):
            for obj in page.get('Contents', []):
                key = obj['Key']
                # Strip the prefix to get the bare filename
                filename = key[len(list_prefix):] if list_prefix else key
                # Skip "directory" placeholder objects (zero-length keys after strip)
                if filename:
                    result[filename] = key
        logger.info(
            "Listed %d objects in s3://%s/%s",
            len(result), silo.bedrock_s3_bucket, list_prefix,
        )
        return result
