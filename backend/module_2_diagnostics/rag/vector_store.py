import hashlib
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any

# Prevent offline HuggingFace Hub network timeouts before SentenceTransformer loads
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from langchain_chroma import Chroma
from langchain_community.document_loaders import TextLoader
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger("healops.diagnostics.vector_store")


class VectorStoreManager:
    """Manages ChromaDB vector database persistence, embedding creation, and similarity queries."""

    def __init__(self, db_dir: str | None = None):
        self.db_dir = db_dir or os.path.join(
            os.path.dirname(__file__), "..", "data", "chroma_db"
        )
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        self.embedding_fn = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={"local_files_only": True},
        )
        self.collection_name = "sre_knowledge_base"
        self._vector_store: Chroma | None = None

    @staticmethod
    def build_query_signature(alert_type: str, logs: str) -> str:
        """Builds a concise, normalized incident signature so query and doc embeddings stay symmetric."""
        clean_logs = re.sub(r"\s+", " ", (logs or "").strip())
        # Keep key exception/function tokens concise (~220 chars) so fixed code length never skews distance
        return f"INCIDENT: {alert_type}\nLOGS: {clean_logs[:220]}"

    def get_vector_store(self) -> Chroma:
        """Retrieves or initializes persistent ChromaDB instance."""
        if self._vector_store is None:
            self._vector_store = Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embedding_fn,
                persist_directory=self.db_dir,
            )
        return self._vector_store

    def ingest_knowledge_base(self, kb_file_path: str | None = None) -> int:
        """
        Reads markdown incident documentation, splits text into semantic chunks,
        and indexes vectors into ChromaDB.
        """
        if kb_file_path is None:
            kb_file_path = os.path.join(
                os.path.dirname(__file__),
                "..",
                "knowledge_base",
                "sample_incidents.md",
            )

        if not os.path.exists(kb_file_path):
            logger.error(f"Knowledge base file missing at: {kb_file_path}")
            return 0

        try:
            loader = TextLoader(kb_file_path, encoding="utf-8")
            documents = loader.load()

            text_splitter = RecursiveCharacterTextSplitter(
                chunk_size=500, chunk_overlap=50
            )
            chunks = text_splitter.split_documents(documents)

            vector_store = self.get_vector_store()
            vector_store.add_documents(chunks)

            logger.info(
                f"Successfully ingested {len(chunks)} chunks into ChromaDB from {kb_file_path}"
            )
            return len(chunks)
        except Exception as e:
            logger.error(f"Error during ChromaDB ingestion: {e}")
            return 0

    def index_successful_remediation(
        self,
        alert_type: str,
        logs: str,
        proposed_code_fix: str,
        execution_id: str = "",
    ) -> bool:
        """
        Adds a verified incident-resolution pair into the ChromaDB knowledge base.

        Called ONLY after a successful remediation execution — never on failure,
        and never merely because the user clicked Approve.

        Deduplication: a SHA-256 hash of (alert_type + logs + fix) is stored as
        metadata. If the same combination is indexed again, the duplicate is
        skipped gracefully.

        Returns True if a new entry was added, False if deduplicated or failed.
        """
        # Embed only concise incident signature to prevent code-length distance skew (< 0.30 matching),
        # while storing VERIFIED FIX in metadata for fast-path retrieval.
        signature_doc = self.build_query_signature(alert_type, logs)
        full_doc_text = (
            f"INCIDENT: {alert_type}\n\n"
            f"LOGS:\n{logs}\n\n"
            f"VERIFIED FIX:\n{proposed_code_fix}"
        )

        # Deterministic deduplication hash
        content_hash = hashlib.sha256(full_doc_text.encode("utf-8")).hexdigest()

        timestamp_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        try:
            vector_store = self.get_vector_store()

            # Check for existing documents with the same hash
            try:
                existing = vector_store.get(
                    where={"content_hash": content_hash},
                    limit=1,
                )
                if existing and existing.get("documents"):
                    logger.info(
                        f"[RAG] Skipping duplicate remediation entry for "
                        f"alert_type={alert_type} (hash={content_hash[:12]}...)"
                    )
                    return False
            except Exception:
                # Chroma may not support the where filter on all versions — proceed anyway
                pass

            doc = Document(
                page_content=signature_doc,
                metadata={
                    "alert_type": alert_type,
                    "execution_id": execution_id,
                    "timestamp": timestamp_str,
                    "content_hash": content_hash,
                    "verified_fix": proposed_code_fix,
                    "source": "healops_verified_remediation",
                },
            )

            vector_store.add_documents([doc])

            logger.info(
                f"[RAG] Successfully indexed verified remediation: "
                f"alert_type={alert_type}, execution_id={execution_id}, "
                f"hash={content_hash[:12]}..."
            )
            return True

        except Exception as e:
            logger.error(
                f"[RAG] Failed to index remediation for execution_id={execution_id}: {e}",
                exc_info=True,
            )
            return False

    def query_similar_incidents(
        self, query_text: str, top_k: int = 3
    ) -> list[dict[str, Any]]:
        """
        Executes vector similarity search against ChromaDB and returns top-K relevant documents.
        """
        vector_store = self.get_vector_store()
        try:
            results = vector_store.similarity_search_with_score(
                query_text, k=top_k
            )
            retrieved_docs = []
            for doc, score in results:
                content = doc.page_content
                verified_fix = (doc.metadata or {}).get("verified_fix")
                if verified_fix and "VERIFIED FIX:" not in content:
                    content = f"{content}\n\nVERIFIED FIX:\n{verified_fix}"
                retrieved_docs.append(
                    {
                        "content": content,
                        "metadata": doc.metadata,
                        "relevance_score": float(score),
                    }
                )
            return retrieved_docs
        except Exception as e:
            logger.error(f"Failed to query ChromaDB: {e}")
            return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    manager = VectorStoreManager()
    count = manager.ingest_knowledge_base()
    print(f"Ingested {count} chunks into ChromaDB vector store.")