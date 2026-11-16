"""
RAG (Retrieval-Augmented Generation) sub-package for ChromaDB index management and vector similarity search.
"""

try:
    from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
except ImportError:
    from module_2_diagnostics.rag.vector_store import VectorStoreManager

__all__ = ["VectorStoreManager"]
