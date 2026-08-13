"""
AWS Bedrock Knowledge Base implementation of the vector store interface.

Documents are ingested and managed externally via the AWS console, AWS CLI,
or Terraform (S3 data sources + ingestion jobs).  Mattin AI uses the KB
exclusively for read-only retrieval via the Bedrock Agent Runtime Retrieve API.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from tools.vector_stores.vector_store_interface import VectorStoreInterface

logger = logging.getLogger(__name__)

_NOT_SUPPORTED_MSG = (
    "Bedrock Knowledge Base stores do not support {operation}. "
    "Document ingestion is managed externally via S3 data sources and "
    "AWS Bedrock ingestion jobs."
)


class BedrockKnowledgeBaseStore(VectorStoreInterface):
    """Read-only VectorStoreInterface backed by an AWS Bedrock Knowledge Base.

    Credentials are resolved from the Silo's linked EmbeddingService
    (Bedrock provider) via ``resolve_bedrock_credentials()``.  The KB ID
    is stored on the Silo's ``bedrock_kb_id`` column.

    Only ``get_retriever`` and ``search_similar_documents`` are implemented.
    All write operations raise ``NotImplementedError`` because document
    lifecycle is managed outside Mattin (AWS console / S3 / ingestion jobs).
    """

    def __init__(self, kb_id: str, creds: dict) -> None:
        """
        Args:
            kb_id: The AWS Bedrock Knowledge Base ID (e.g. ``"ABCDEF1234"``).
            creds: boto3/LangChain credential kwargs produced by
                ``resolve_bedrock_credentials(embedding_service)``.
                Keys: ``region_name``, and optionally ``aws_access_key_id``,
                ``aws_secret_access_key``, ``aws_session_token``.
        """
        self._kb_id = kb_id
        self._creds = creds

    # ------------------------------------------------------------------
    # Read operations (implemented)
    # ------------------------------------------------------------------

    def get_retriever(
        self,
        collection_name: str,
        embedding_service=None,
        search_params: Optional[Dict[str, Any]] = None,
        use_async: bool = False,
        search_type: str = "similarity",
        **kwargs,
    ) -> BaseRetriever:
        """Return an ``AmazonKnowledgeBasesRetriever`` for this KB.

        ``collection_name`` and ``embedding_service`` are ignored — the KB ID
        and credentials were bound at construction time.  ``search_params['k']``
        maps to ``numberOfResults`` (default 30).
        """
        from langchain_aws.retrievers import AmazonKnowledgeBasesRetriever

        k = int((search_params or {}).get("k", 30))
        retriever = AmazonKnowledgeBasesRetriever(
            knowledge_base_id=self._kb_id,
            retrieval_config={
                "vectorSearchConfiguration": {
                    "numberOfResults": k,
                }
            },
            **self._creds,
        )
        logger.debug(
            "BedrockKnowledgeBaseStore: retriever built for kb_id=%s, k=%d",
            self._kb_id,
            k,
        )
        return retriever

    def search_similar_documents(
        self,
        collection_name: str,
        query: str,
        embedding_service=None,
        filter_metadata: Optional[Dict[str, Any]] = None,
        k: int = 5,
        search_type: str = "similarity",
        score_threshold: Optional[float] = None,
        fetch_k: Optional[int] = None,
        lambda_mult: Optional[float] = None,
    ) -> List[Document]:
        """Search the Bedrock KB synchronously via the Retrieve API."""
        retriever = self.get_retriever(
            collection_name=collection_name,
            search_params={"k": k},
        )
        return retriever.get_relevant_documents(query)

    def collection_exists(self, collection_name: str) -> bool:
        """Always returns True — the KB is external and assumed to exist."""
        return True

    def count_documents(
        self,
        collection_name: str,
        filter_metadata: Optional[Dict[str, Any]] = None,
        min_content_length: Optional[int] = None,
        max_content_length: Optional[int] = None,
    ) -> int:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="document count queries")
        )

    def get_distinct_metadata_values(
        self,
        collection_name: str,
        field: str,
        prefix: Optional[str] = None,
        limit: int = 100,
    ) -> List[str]:
        """Returns an empty list — metadata facets are not exposed by the Retrieve API."""
        return []

    # ------------------------------------------------------------------
    # Write operations (not supported — KB is managed externally)
    # ------------------------------------------------------------------

    def index_documents(
        self,
        collection_name: str,
        documents: List[Document],
        embedding_service=None,
    ) -> None:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="document indexing")
        )

    def delete_documents(
        self,
        collection_name: str,
        ids,
        embedding_service=None,
    ) -> None:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="document deletion")
        )

    def delete_documents_excluding(
        self,
        collection_name: str,
        filter_metadata: Dict[str, Any],
        exclude: Dict[str, Any],
        embedding_service=None,
    ) -> None:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="selective document deletion")
        )

    def delete_collection(
        self,
        collection_name: str,
        embedding_service=None,
    ) -> None:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="collection deletion")
        )

    def update_documents_metadata(
        self,
        collection_name: str,
        filter_metadata: Dict[str, Any],
        metadata_updates: Dict[str, Any],
        replace: bool = False,
    ) -> int:
        raise NotImplementedError(
            _NOT_SUPPORTED_MSG.format(operation="metadata updates")
        )
