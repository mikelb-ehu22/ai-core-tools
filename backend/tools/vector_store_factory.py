"""
Unified VectorStore facade that replaces PGVectorTools.

This module provides a unified interface for vector database operations,
abstracting away the underlying implementation (PGVector, Qdrant, etc.).
It serves as a drop-in replacement for the deprecated PGVectorTools class.

Includes factory logic for creating vector store instances based on configuration.
"""

import config
from typing import List, Optional, Dict

from tools.vector_stores.vector_store_interface import VectorStoreInterface
from utils.logger import get_logger

logger = get_logger(__name__)


class VectorStoreFactory:

    # Supported vector database types (including future planned support)
    SUPPORTED_TYPES = {
        'PGVECTOR': 'PGVector (PostgreSQL with pgvector extension)',
        'QDRANT': 'Qdrant vector database',
        'BEDROCK_KB': 'AWS Bedrock Knowledge Base (read-only, externally managed)',
        'PINECONE': 'Pinecone vector database (future support)',
        'WEAVIATE': 'Weaviate vector database (future support)',
        'CHROMA': 'Chroma vector database (future support)',
    }

    # Types backed by a self-managed index (PGVector / Qdrant singletons).
    # Used by domain_service and repository_service to gate ingestion support.
    IMPLEMENTED_TYPES = ('PGVECTOR', 'QDRANT')

    # All vector DB types valid for Silo creation (includes read-only external backends).
    SILO_VECTOR_DB_TYPES = ('PGVECTOR', 'QDRANT', 'BEDROCK_KB')

    _instances: Dict[str, VectorStoreInterface] = {}

    @staticmethod
    def get_vector_store(db, vector_db_type: Optional[str] = None) -> VectorStoreInterface:
        """Return a cached vector store instance for the requested backend."""

        resolved_type = (vector_db_type or 'PGVECTOR').upper()

        if resolved_type not in VectorStoreFactory.SUPPORTED_TYPES:
            supported = ', '.join(VectorStoreFactory.SUPPORTED_TYPES.keys())
            raise ValueError(
                f"Unsupported VECTOR_DB_TYPE: {resolved_type}. Supported types: {supported}"
            )

        if resolved_type not in VectorStoreFactory.IMPLEMENTED_TYPES:
            raise NotImplementedError(
                f"{resolved_type} support is planned but not yet implemented. Currently available: "
                f"{', '.join(VectorStoreFactory.IMPLEMENTED_TYPES)}"
            )

        if resolved_type in VectorStoreFactory._instances:
            return VectorStoreFactory._instances[resolved_type]

        logger.info("Initializing vector store backend: %s", resolved_type)

        if resolved_type == 'PGVECTOR':
            instance = VectorStoreFactory._create_pgvector_backend(db)
        elif resolved_type == 'QDRANT':
            instance = VectorStoreFactory._create_qdrant_backend(db)
        else:
            # Guard clause for future implementations
            raise NotImplementedError(f"Vector DB type {resolved_type} is not implemented yet")

        VectorStoreFactory._instances[resolved_type] = instance
        return instance

    @staticmethod
    def get_available_type_options() -> List[Dict[str, str]]:
        """Expose self-managed vector DB choices (PGVector, Qdrant) for repositories and domains."""

        options: List[Dict[str, str]] = []
        for key in VectorStoreFactory.IMPLEMENTED_TYPES:
            label = VectorStoreFactory.SUPPORTED_TYPES.get(key, key)
            options.append({
                'code': key,
                'label': label
            })
        return options

    @staticmethod
    def get_silo_type_options() -> List[Dict[str, str]]:
        """Expose all valid silo vector DB choices, including read-only external backends."""

        options: List[Dict[str, str]] = []
        for key in VectorStoreFactory.SILO_VECTOR_DB_TYPES:
            label = VectorStoreFactory.SUPPORTED_TYPES.get(key, key)
            options.append({
                'code': key,
                'label': label
            })
        return options

    @staticmethod
    def get_bedrock_kb_store(silo) -> VectorStoreInterface:
        """Return a per-silo BedrockKnowledgeBaseStore for the given Silo.

        Unlike the singleton stores returned by ``get_vector_store``, Bedrock KB
        stores are instantiated per call because each silo may reference a
        different KB ID and credentials.

        Args:
            silo: Silo ORM instance with ``bedrock_kb_id`` set and a linked
                ``embedding_service`` of provider Bedrock (used for credentials).

        Raises:
            ValueError: If ``bedrock_kb_id`` or ``embedding_service`` is missing.
        """
        from tools.vector_stores.bedrock_kb_store import BedrockKnowledgeBaseStore
        from tools.aws_bedrock_utils import resolve_bedrock_credentials

        kb_id = getattr(silo, 'bedrock_kb_id', None)
        if not kb_id:
            raise ValueError(
                f"Silo {getattr(silo, 'silo_id', '?')} is of type BEDROCK_KB "
                "but has no bedrock_kb_id configured."
            )
        embedding_service = getattr(silo, 'embedding_service', None)
        if not embedding_service:
            raise ValueError(
                f"Silo {getattr(silo, 'silo_id', '?')} is of type BEDROCK_KB "
                "but has no embedding service configured (required for AWS credentials)."
            )

        creds = resolve_bedrock_credentials(embedding_service)
        logger.info(
            "BedrockKnowledgeBaseStore: initialising for kb_id=%s, region=%s",
            kb_id,
            creds.get('region_name'),
        )
        return BedrockKnowledgeBaseStore(kb_id=kb_id, creds=creds)
        
    
    @staticmethod
    def _create_pgvector_backend(db) -> VectorStoreInterface:
        """
        Create PGVector backend instance.
        
        Args:
            db: Database object
            
        Returns:
            PGVectorStore instance
        """
        from tools.vector_stores.pgvector_store import PGVectorStore
        
        logger.debug("Creating PGVector store with existing database connection")
        instance = PGVectorStore(db)
        try:
            # Ensure the backend tables exist so first-index workflows don't fail
            instance.ensure_backend_ready()
        except Exception as exc:
            logger.warning("PGVector backend readiness check failed: %s", exc)
        return instance
    
    @staticmethod
    def _create_qdrant_backend(db) -> VectorStoreInterface:
        """
        Create Qdrant backend instance.
        
        Args:
            db: Database object (passed for API consistency)
            
        Returns:
            QdrantStore instance
            
        Raises:
            ValueError: If required Qdrant configuration is missing
        """
        from tools.vector_stores.qdrant_store import QdrantStore
        
        if not config.QDRANT_URL:
            raise ValueError(
                "QDRANT_URL environment variable is required when VECTOR_DB_TYPE=QDRANT"
            )
        
        logger.debug(f"Creating Qdrant store with URL: {config.QDRANT_URL}")
        return QdrantStore(
            db=db,
            url=config.QDRANT_URL,
            api_key=config.QDRANT_API_KEY,
            prefer_grpc=config.QDRANT_PREFER_GRPC
        )