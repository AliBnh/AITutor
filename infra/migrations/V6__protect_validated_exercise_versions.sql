BEGIN;

CREATE FUNCTION content.protect_decided_exercise() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.version IS DISTINCT FROM OLD.version THEN
        IF NEW.version <= OLD.version OR NEW.publication_state NOT IN ('DRAFT', 'PENDING_VALIDATION') THEN
            RAISE EXCEPTION 'An exercise revision must advance its version and require validation';
        END IF;
        RETURN NEW;
    END IF;

    IF (OLD.publication_state = 'WITHDRAWN' AND NEW.publication_state <> 'WITHDRAWN')
       OR (OLD.publication_state = 'PUBLISHED'
           AND NEW.publication_state NOT IN ('PUBLISHED', 'WITHDRAWN'))
    THEN
        RAISE EXCEPTION 'Returning a published or withdrawn exercise to draft requires a new version';
    END IF;

    IF ROW(NEW.public_id, NEW.title, NEW.statement_latex, NEW.solution_latex,
           NEW.difficulty, NEW.in_program, NEW.needs_solution, NEW.language,
           NEW.origin, NEW.source_url, NEW.total_points, NEW.grading_notes, NEW.rubric_version)
       IS DISTINCT FROM
       ROW(OLD.public_id, OLD.title, OLD.statement_latex, OLD.solution_latex,
           OLD.difficulty, OLD.in_program, OLD.needs_solution, OLD.language,
           OLD.origin, OLD.source_url, OLD.total_points, OLD.grading_notes, OLD.rubric_version)
       AND EXISTS (
           SELECT 1 FROM content.version_publication_decisions AS d
            WHERE d.exercise_id = OLD.id AND d.exercise_version = OLD.version
       )
    THEN
        RAISE EXCEPTION 'A decided exercise requires a new version for content changes';
    END IF;
    IF NEW.publication_state = 'PUBLISHED' AND OLD.publication_state IS DISTINCT FROM 'PUBLISHED'
       AND (OLD.publication_state = 'WITHDRAWN' OR NOT EXISTS (
           SELECT 1 FROM content.version_publication_decisions AS d
            WHERE d.exercise_id = NEW.id AND d.exercise_version = NEW.version AND d.outcome = 'PASS'
       ))
    THEN
        RAISE EXCEPTION 'Publishing requires a passing decision on a current, non-withdrawn version';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER protect_decided_exercise
    BEFORE UPDATE ON content.exercises
    FOR EACH ROW EXECUTE FUNCTION content.protect_decided_exercise();

CREATE FUNCTION content.protect_current_decided_rubric() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    parent_id BIGINT;
    edited_rubric VARCHAR(50);
    current_exercise RECORD;
BEGIN
    IF TG_OP = 'UPDATE'
       AND ROW(NEW.exercise_id, NEW.rubric_version) IS DISTINCT FROM ROW(OLD.exercise_id, OLD.rubric_version)
    THEN
        RAISE EXCEPTION 'Create a separate rubric step for a new exercise or rubric version';
    END IF;
    IF TG_OP = 'DELETE' THEN
        parent_id := OLD.exercise_id;
        edited_rubric := OLD.rubric_version;
    ELSE
        parent_id := NEW.exercise_id;
        edited_rubric := NEW.rubric_version;
    END IF;

    -- Share the same row lock used when reading the rubric for validation.
    SELECT id, version, rubric_version INTO current_exercise
      FROM content.exercises WHERE id = parent_id FOR UPDATE;
    IF current_exercise.rubric_version = edited_rubric AND EXISTS (
        SELECT 1 FROM content.version_publication_decisions AS d
         WHERE d.exercise_id = parent_id AND d.exercise_version = current_exercise.version
    )
    THEN
        RAISE EXCEPTION 'A decided exercise requires a new version for rubric changes';
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER protect_current_decided_rubric
    BEFORE INSERT OR UPDATE OR DELETE ON content.rubric_steps
    FOR EACH ROW EXECUTE FUNCTION content.protect_current_decided_rubric();

COMMIT;
