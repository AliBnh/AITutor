from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from content import Exercise, QUADRATIC_GUIDANCE, math_outcome
from graph import advanced_unlocked, prerequisite_graph
from rag import OUTSIDE, Retrieval, dense_candidates, normalize, search
from deliver_publication_outbox import point_id
from compile_curated import BASE, compile_chapter


def test_prerequisites_allow_component_entry_and_require_external_mastery():
    graph = prerequisite_graph([("a", "b"), ("b", "c"), ("c", "a"), ("b", "d")], "a")
    assert graph["components"] == [["a", "b", "c"], ["d"]]
    assert not advanced_unlocked(graph, {"d": .59})
    assert advanced_unlocked(graph, {"d": .6})
    assert not advanced_unlocked(graph, {"a": 1, "b": 1, "c": 1})


def test_curated_digest_ignores_checkout_line_endings_but_detects_text_changes(tmp_path):
    source = BASE / "ch07-polynomes.md"
    data = source.read_bytes().replace(b"\r\n", b"\n")
    target = tmp_path / source.name
    target.write_bytes(data.replace(b"\n", b"\r\n"))
    assert compile_chapter(source)["source_sha256"] == compile_chapter(target)["source_sha256"]
    target.write_bytes(data.replace(b"## Cours\n", b"## Cours\n\n", 1))
    assert compile_chapter(source)["source_sha256"] != compile_chapter(target)["source_sha256"]


def test_graph_does_not_recurse_over_long_paths():
    graph = prerequisite_graph(((str(i), str(i + 1)) for i in range(1200)), "0")
    assert len(graph["components"]) == 1201


def quadratic(b):
    return Exercise.model_validate({"title": "Polynôme", "difficulty": "INTERMEDIATE",
        "skills": ["CH7_POLYNOMIALS"], "totalPoints": "3",
        "statementLatex": "Déterminer P de degré 2 tel que P(0)=2 et P(1)=4 et P(-1)=6.",
        "solutionLatex": "Poser P(x)=ax²+bx+c. Résoudre le système obtenu avec les trois observations. "
                         f"On trouve a=3, b={b}, c=2. Vérifier ces coefficients dans les trois équations.",
        "criteria": [{"points": 1, "guidance": guide} for guide in QUADRATIC_GUIDANCE],
        "quadratic": {"observations": [["0","2"],["1","4"],["-1","6"]], "coefficients": ["3",b,"2"]}})


def test_publication_checks_math_scope_and_rubric_sum():
    correct = quadratic("-1")
    assert math_outcome(correct) == "PASS"
    assert math_outcome(quadratic("1")) == "FAIL"
    assert math_outcome(correct.model_copy(update={"skills": ["CH2_ARITHMETIC"]})) == "FAIL"
    assert math_outcome(correct.model_copy(update={"totalPoints": 4})) == "FAIL"
    assert math_outcome(correct.model_copy(update={"quadratic": None})) == "INCONCLUSIVE"
    assert math_outcome(correct.model_copy(update={"solutionLatex": "x=17"})) == "INCONCLUSIVE"


def test_retrieval_ignores_stale_payload_and_distinguishes_scope():
    assert OUTSIDE.search(normalize("Une intégrale de Riemann"))
    assert not OUTSIDE.search(normalize("Une explication élaborée"))
    body = Retrieval(query="Quel est le résultat ?")
    rows = [{"public_id":"one","title":"Polynôme","statement_latex":"Résoudre P(x)=0","version":2}]
    stale = SimpleNamespace(payload={"content_id":"one","version":1},score=.99)
    assert search(body, rows, [stale], lambda *_: [1.0]) == []
    fresh = SimpleNamespace(payload={"content_id":"one","version":2},score=.99)
    assert search(body,rows,[fresh],lambda *_:[1.0])[0]["version"] == 2


def test_dense_limit_is_applied_after_skill_and_version_filter():
    from qdrant_client import QdrantClient, models

    client = QdrantClient(":memory:")
    try:
        client.create_collection("test", vectors_config=models.VectorParams(
            size=2, distance=models.Distance.COSINE))
        indexed = [
            (f"other-{index}", 1, [1.0, 0.0]) for index in range(35)
        ] + [("eligible", 1, [1.0, 0.0]), ("eligible", 2, [0.8, 0.6])]
        client.upsert("test", [
            models.PointStruct(id=point_id(identifier, version), vector=vector, payload={
                "content_id": identifier, "version": version, "track": "TRONC_COMMUN_BIOF",
                "in_program": True, "publication_state": "PUBLISHED",
            })
            for identifier, version, vector in indexed
        ])
        hits = dense_candidates([{"public_id": "eligible", "version": 2}], client, [1, 0], "test")
        assert [hit.id for hit in hits] == [point_id("eligible", 2)]
    finally:
        client.close()
