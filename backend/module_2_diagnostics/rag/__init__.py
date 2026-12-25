"""
RAG (Retrieval-Augmented Generation) sub-package for ChromaDB index management,
AST dependency graph indexing, and vector similarity search.
"""

try:
    from backend.module_2_diagnostics.rag.ast_graph_indexer import (
        ASTGraphIndexer,
        splice_function_into_source,
    )
    from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
except ImportError:
    from module_2_diagnostics.rag.ast_graph_indexer import (
        ASTGraphIndexer,
        splice_function_into_source,
    )
    from module_2_diagnostics.rag.vector_store import VectorStoreManager

__all__ = ["ASTGraphIndexer", "VectorStoreManager", "splice_function_into_source"]
