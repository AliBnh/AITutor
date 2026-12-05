"""Compile original French content into draft DTOs for verification."""
import argparse
import hashlib
import json
from pathlib import Path
import re

BASE = Path(__file__).resolve().parents[1] / "curated"
HEADING = re.compile(r"^### ([A-Z][0-9]{2}-[0-9]{2}) · (.+?) · ([1-9][0-9]*) points?$")
CRITERION = re.compile(r"(.+?) \(([1-9][0-9]*)\)$")


def compile_chapter(path):
    # Git may check out text with CRLF. Bind verification to the same
    # catalogue bytes on all platforms, ignoring only this transport detail.
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    content = raw.decode("utf-8-sig")
    overview, sections = content.split("## Exercices et corrigés\n", 1)
    chapter_match = re.match(r"# Chapitre ([0-9]+) · (.+)\n", overview)
    if not chapter_match:
        raise ValueError(f"Invalid chapter heading: {path.name}")
    chapter = int(chapter_match[1])
    if not 1 <= chapter <= 15:
        raise ValueError(f"Chapter outside the curriculum: {chapter}")
    course = overview.split("## Cours\n", 1)[1].strip()
    if not course:
        raise ValueError(f"Missing course: {path.name}")
    digest = hashlib.sha256(raw).hexdigest()
    exercises = []
    seen = set()
    statements = set()
    for section in re.split(r"(?m)(?=^### )", sections.strip()):
        if not section.strip():
            continue
        title_line, body = section.split("\n", 1)
        match = HEADING.fullmatch(title_line)
        if not match:
            raise ValueError(f"Invalid exercise heading: {title_line}")
        identifier, title, total = match[1], match[2], int(match[3])
        if int(identifier[1:3]) != chapter or identifier in seen:
            raise ValueError(f"Invalid or repeated exercise ID: {identifier}")
        seen.add(identifier)
        statement, remainder = body.split("**Corrigé.**", 1)
        solution, rubric = remainder.split("**Barème.**", 1)
        if not statement.strip() or not solution.strip():
            raise ValueError(f"Incomplete exercise: {identifier}")
        canonical_statement = " ".join(statement.casefold().split())
        if canonical_statement in statements:
            raise ValueError(f"Repeated statement: {identifier}")
        statements.add(canonical_statement)
        criteria = []
        for index, part in enumerate(rubric.strip().rstrip(".").split(";"), 1):
            criterion = CRITERION.fullmatch(part.strip())
            if not criterion:
                raise ValueError(f"Invalid rubric criterion for {identifier}: {part}")
            criteria.append({"step_number": index, "scoring_guidance": criterion[1],
                             "allocated_points": int(criterion[2])})
        if sum(item["allocated_points"] for item in criteria) != total:
            raise ValueError(f"Unbalanced rubric: {identifier}")
        exercises.append({
            "record_id": identifier, "chapter": chapter, "title": title,
            "statement": statement.strip(), "worked_solution": solution.strip(),
            "criteria": criteria, "total_points": total,
            "publication_state": "DRAFT", "source_kind": "ORIGINAL_AI_AUTHORED",
            "source_file": path.name, "source_sha256": digest,
        })
    return {"chapter": chapter, "title": chapter_match[2], "course": course,
            "exercises": exercises, "source_sha256": digest}


def compile_catalog(directory=BASE):
    chapters = [compile_chapter(path) for path in sorted(directory.glob("ch*.md"))]
    if not chapters or len({chapter["chapter"] for chapter in chapters}) != len(chapters):
        raise ValueError("Expected at least one chapter and unique chapter numbers")
    reference_path = directory / "reference_cases.json"
    reserved = (set(json.loads(reference_path.read_text(encoding="utf-8-sig")))
                if reference_path.is_file() else set())
    for chapter in chapters:
        for item in chapter["exercises"]:
            item["evaluation_only"] = item["record_id"] in reserved
    return chapters


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=BASE)
    args = parser.parse_args()
    print(json.dumps(compile_catalog(args.directory), ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()


