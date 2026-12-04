-- V3__seed_junctions.sql — chapter_skills links for the 15 seed skills.
-- Seed skill codes are CH{n}_XXX; chapter number = digits after 'CH'.
BEGIN;

INSERT INTO curriculum.chapter_skills (chapter_id, skill_id)
SELECT c.id, s.id
FROM curriculum.chapters c
JOIN curriculum.skills s
  ON (regexp_match(s.code, '^CH(\d+)'))[1]::int = c.order_index;

COMMIT;
