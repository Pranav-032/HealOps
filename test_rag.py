import sys

sys.path.insert(0, 'D:/HealOps')
try:
    from backend.module_2_diagnostics.rag.vector_store import VectorStoreManager
except ImportError:
    from module_2_diagnostics.rag.vector_store import VectorStoreManager

vsm = VectorStoreManager()
vs = vsm.get_vector_store()

# Check collection count
print(f"Vector store collection: {vsm.collection_name}")
try:
    count = vs._collection.count()
    print(f"Total documents in ChromaDB: {count}")
except:
    results = vs.similarity_search("memory leak", k=3)
    print(f"Search returned {len(results)} results")
    for r in results:
        meta = r.metadata
        print(f"  - alert_type={meta.get('alert_type')} | source={meta.get('source')} | ts={meta.get('timestamp','')[:30]}")
