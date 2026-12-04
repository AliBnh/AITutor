import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue
from fastembed import TextEmbedding

c = QdrantClient(url="http://localhost:6333")
info = c.get_collection("curriculum_tc_biof")
total = info.points_count
print("Total points in Qdrant:", total)

mandatory = Filter(must=[
    FieldCondition(key="track",     match=MatchValue(value="TRONC_COMMUN_BIOF")),
    FieldCondition(key="in_program", match=MatchValue(value=True)),
])
bad_f = Filter(must=[FieldCondition(key="in_program", match=MatchValue(value=False))])
bad, _ = c.scroll("curriculum_tc_biof", scroll_filter=bad_f, limit=5, with_payload=False)
print("Out-of-program points (must be 0):", len(bad))

m = TextEmbedding("nomic-ai/nomic-embed-text-v1.5")

def search(query_text, filt, limit=3):
    vec = list(m.embed([f"search_document: {query_text}"]))[0].tolist()
    results = c.query_points(
        collection_name="curriculum_tc_biof",
        query=vec,
        query_filter=filt,
        limit=limit,
        with_payload=True,
    )
    return results.points

# In-program query
hits = search("Factoriser un polynome du 3e degre", mandatory)
print("In-program query top 3:")
for h in hits:
    print(f"  score={h.score:.3f} type={h.payload.get('type')} ch={h.payload.get('chapter_ids')}")

# OOP query — filter must still apply
oop = search("integrale de Riemann", mandatory)
print("OOP query results (all must be in-program content):", len(oop))
for h in oop:
    in_p = h.payload.get("in_program")
    print(f"  score={h.score:.3f} in_program={in_p} ch={h.payload.get('chapter_ids')}")
