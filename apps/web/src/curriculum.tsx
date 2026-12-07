import { lazy, Suspense, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { api } from "./session";
import { Practice } from "./practice";
import { FeedbackPanel } from "./feedback";
import "katex/dist/katex.min.css";

const Prerequisites = lazy(() => import("./prerequisites"));

type Skill = { id: string; code: string; name: string; inProgram: boolean };
type Chapter = { id: string; title: string; semester: number; skills: Skill[] };
type Course = {
  conceptSummaryLatex: string;
  keyTheoremsLatex: string | null;
  workedExamplesLatex: string | null;
};
type Exercise = {
  id: string;
  version: number;
  title: string;
  statementLatex: string;
  difficulty: string;
};
type Rubric = {
  totalPoints: number;
  steps: { stepNumber: number; allocatedPoints: number }[];
};

function load<T>(path: string) {
  return api.get<T>(path).then(({ data }) => data);
}

const courseMath =
  /[ℕℤ𝔻ℚℝ](?:[⊂⊆][ℕℤ𝔻ℚℝ])*|√[0-9]+|\b[0-9]+\/[1-9][0-9]*\b|\b[\w]+[²³⁴ⁿ]|(?:\b(?:sin|cos|tan) )?[\wαπθ|]+(?:[=≤≥≠+−][\wαπθ|]+)+|[\w]*[απθ]/gu;

function formatCourseMath(text: string) {
  const symbols: Record<string, string> = {
    ℕ: "\\mathbb{N}",
    ℤ: "\\mathbb{Z}",
    𝔻: "\\mathbb{D}",
    ℚ: "\\mathbb{Q}",
    ℝ: "\\mathbb{R}",
    "⊂": "\\subset ",
    "⊆": "\\subseteq ",
    "²": "^2",
    "³": "^3",
    "⁴": "^4",
    ⁿ: "^n",
    α: "\\alpha ",
    π: "\\pi ",
    θ: "\\theta ",
    "≤": "\\le ",
    "≥": "\\ge ",
    "≠": "\\ne ",
    "−": "-",
  };
  return text
    .split(/(\${1,2}[\s\S]*?\${1,2}|`[^`]*`)/g)
    .map((part, index) =>
      index % 2
        ? part
        : part.replace(courseMath, (token) => {
            if (token.startsWith("√")) return `$\\sqrt{${token.slice(1)}}$`;
            if (token.includes("/")) {
              const [numerator, denominator] = token.split("/");
              return `$\\frac{${numerator}}{${denominator}}$`;
            }
            const formula = Array.from(
              token,
              (character) => symbols[character] ?? character,
            ).join("");
            return `$${formula.replace(/^(sin|cos|tan) /, "\\$1 ").trimEnd()}$`;
          }),
    )
    .join("");
}

function MathContent({
  children,
  course = false,
}: {
  children: string;
  course?: boolean;
}) {
  return (
    <div className="math-content">
      <ReactMarkdown
        remarkPlugins={[remarkMath]}
        rehypePlugins={[[rehypeKatex, { trust: false }]]}
      >
        {course ? formatCourseMath(children) : children}
      </ReactMarkdown>
    </div>
  );
}

export function SubmissionResultPage() {
  const { id = "" } = useParams();
  return (
    <div className="catalogue">
      <Link to="/programme">Retour au programme</Link>
      <h1>Résultat de la tentative</h1>
      <FeedbackPanel
        key={id}
        id={id}
        renderMath={(value) => <MathContent>{value}</MathContent>}
      />
    </div>
  );
}

function ConceptHelp({ skillId }: { skillId: string }) {
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [isPending, setPending] = useState(false);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        setPending(true);
        setAnswer("");
        void api
          .post<{ conceptLatex: string }>(
            "/tutor/concept",
            {
              skillId,
              question,
            },
            { timeout: 50000 },
          )
          .then(({ data }) => setAnswer(data.conceptLatex))
          .catch(() =>
            setAnswer("Le tuteur n’a pas trouvé de réponse dans ce cours."),
          )
          .finally(() => setPending(false));
      }}
    >
      <label htmlFor="concept-question">Question sur ce cours</label>
      <input
        id="concept-question"
        value={question}
        minLength={3}
        maxLength={500}
        onChange={(event) => setQuestion(event.target.value)}
        required
      />
      <button type="submit" disabled={question.trim().length < 3 || isPending}>
        Demander une explication
      </button>
      <div aria-live="polite">
        {isPending
          ? "Recherche dans le programme…"
          : answer && <MathContent>{answer}</MathContent>}
      </div>
    </form>
  );
}

function Status({ failed, loading }: { failed: boolean; loading: boolean }) {
  if (failed)
    return (
      <p role="alert">
        Le contenu est indisponible. Réessayez dans un instant.
      </p>
    );
  return loading ? <p role="status">Chargement…</p> : null;
}

function ChapterSkills({
  chapter,
  includeOutside,
}: {
  chapter: Chapter;
  includeOutside: boolean;
}) {
  const expanded = useQuery({
    queryKey: ["chapter", chapter.id, "all"],
    queryFn: () =>
      load<Skill[]>(`/curriculum/chapters/${chapter.id}/skills?filter=all`),
    enabled: includeOutside,
  });
  const skills = includeOutside
    ? (expanded.data ?? chapter.skills)
    : chapter.skills;
  return (
    <>
      {includeOutside && (
        <Status failed={expanded.isError} loading={expanded.isPending} />
      )}
      <ul>
        {skills.map((skill) => (
          <li key={skill.id}>
            {skill.inProgram ? (
              <Link to={`/programme/competences/${skill.id}`}>
                {skill.name}
              </Link>
            ) : (
              <>
                <s>{skill.name}</s> <span className="hint">Hors programme</span>
              </>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

export function CurriculumPage() {
  const chapters = useQuery({
    queryKey: ["chapters"],
    queryFn: () => load<Chapter[]>("/curriculum/chapters"),
  });
  const [includeOutside, setIncludeOutside] = useState(false);
  const [search, setSearch] = useState("");
  const matching = chapters.data?.filter((chapter) =>
    [chapter.title, ...chapter.skills.map((skill) => skill.name)].some((name) =>
      name
        .toLocaleLowerCase("fr")
        .includes(search.trim().toLocaleLowerCase("fr")),
    ),
  );
  return (
    <section className="catalogue">
      <p className="eyebrow">Tronc commun · Sciences BIOF</p>
      <h1>Programme de mathématiques</h1>
      <label className="catalogue-search">
        Rechercher un chapitre
        <input
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Ex. Polynômes"
        />
      </label>
      <label className="scope-option">
        <input
          type="checkbox"
          checked={includeOutside}
          onChange={(event) => setIncludeOutside(event.target.checked)}
        />{" "}
        Afficher les compétences hors programme
      </label>
      <Status failed={chapters.isError} loading={chapters.isPending} />
      {matching?.length === 0 && <p role="status">Aucun chapitre trouvé.</p>}
      {matching?.map((chapter) => (
        <details key={chapter.id} className="chapter">
          <summary>{chapter.title}</summary>
          <ChapterSkills chapter={chapter} includeOutside={includeOutside} />
        </details>
      ))}
    </section>
  );
}

function ExerciseList({ skill }: { skill: string }) {
  const [offset, setOffset] = useState(0);
  const [difficulty, setDifficulty] = useState("");
  const results = useQuery({
    queryKey: ["exercises", skill, difficulty, offset],
    queryFn: () =>
      load<{ items: Exercise[]; hasMore: boolean }>(
        `/content/exercises?skill=${encodeURIComponent(skill)}&limit=10&offset=${offset}${difficulty ? `&difficulty=${difficulty}` : ""}`,
      ),
  });
  return (
    <>
      <label className="catalogue-controls">
        Niveau
        <select
          value={difficulty}
          onChange={(event) => {
            setDifficulty(event.target.value);
            setOffset(0);
          }}
        >
          <option value="">Tous les niveaux</option>
          <option value="FOUNDATIONAL">Fondamental</option>
          <option value="INTERMEDIATE">Intermédiaire</option>
          <option value="ADVANCED">Avancé</option>
          <option value="EXAM_CHALLENGE">Défi d’examen</option>
        </select>
      </label>
      <Status failed={results.isError} loading={results.isPending} />
      {results.data?.items.length === 0 && <p>Aucun exercice publié.</p>}
      <ul>
        {results.data?.items.map((exercise) => (
          <li key={exercise.id}>
            <Link to={`/programme/exercices/${exercise.id}`}>
              {exercise.title}
            </Link>
          </li>
        ))}
      </ul>
      <div className="catalogue-controls">
        {offset > 0 && (
          <button onClick={() => setOffset((old) => old - 10)}>
            Page précédente
          </button>
        )}
        {results.data?.hasMore && (
          <button onClick={() => setOffset((old) => old + 10)}>
            Page suivante
          </button>
        )}
      </div>
    </>
  );
}

export function SkillPage() {
  const { id = "" } = useParams();
  const [section, setSection] = useState<"Cours" | "Exercices" | "Prérequis">(
    "Cours",
  );
  const chapters = useQuery({
    queryKey: ["chapters"],
    queryFn: () => load<Chapter[]>("/curriculum/chapters"),
  });
  const skills = chapters.data?.flatMap((chapter) => chapter.skills) ?? [];
  const skill = skills.find((item) => item.id === id);
  const course = useQuery({
    queryKey: ["course", id],
    queryFn: () => load<Course>(`/curriculum/skills/${id}/summary`),
    enabled: Boolean(skill) && section === "Cours",
  });
  return (
    <section className="catalogue">
      <Link to="/programme">Retour au programme</Link>
      <Status failed={chapters.isError} loading={chapters.isPending} />
      {!skill && chapters.isSuccess && <p>Compétence indisponible.</p>}
      {skill && (
        <>
          <h1>{skill.name}</h1>
          <nav
            aria-label="Contenu de la compétence"
            className="catalogue-controls"
          >
            {(["Cours", "Exercices", "Prérequis"] as const).map((tab) => (
              <button
                key={tab}
                aria-pressed={section === tab}
                onClick={() => setSection(tab)}
              >
                {tab}
              </button>
            ))}
          </nav>
          {section === "Cours" && (
            <>
              <Status failed={course.isError} loading={course.isPending} />
              {course.data && (
                <>
                  <MathContent course>
                    {course.data.conceptSummaryLatex}
                  </MathContent>
                  <ConceptHelp key={id} skillId={id} />
                  {course.data.keyTheoremsLatex && (
                    <details>
                      <summary>Théorèmes</summary>
                      <MathContent course>
                        {course.data.keyTheoremsLatex}
                      </MathContent>
                    </details>
                  )}
                  {course.data.workedExamplesLatex && (
                    <details>
                      <summary>Exemples corrigés</summary>
                      <MathContent course>
                        {course.data.workedExamplesLatex}
                      </MathContent>
                    </details>
                  )}
                </>
              )}
            </>
          )}
          {section === "Exercices" && (
            <ExerciseList key={id} skill={skill.code} />
          )}
          {section === "Prérequis" && (
            <Suspense fallback={<p role="status">Chargement du graphe…</p>}>
              <Prerequisites
                id={id}
                names={new Map(skills.map((item) => [item.id, item.name]))}
              />
            </Suspense>
          )}
        </>
      )}
    </section>
  );
}

export function ExercisePage() {
  const { id = "" } = useParams();
  const exercise = useQuery({
    queryKey: ["exercise", id],
    queryFn: () => load<Exercise>(`/content/exercises/${id}`),
  });
  const rubric = useQuery({
    queryKey: ["rubric", id],
    queryFn: () => load<Rubric>(`/content/exercises/${id}/rubric`),
    enabled: exercise.isSuccess,
  });
  return (
    <section className="catalogue">
      <Link to="/programme">Retour au programme</Link>
      <Status failed={exercise.isError} loading={exercise.isPending} />
      {exercise.data && (
        <>
          <h1>{exercise.data.title}</h1>
          <div className="practice-layout">
            <div>
              <MathContent>{exercise.data.statementLatex}</MathContent>
              <h2>Barème</h2>
              <Status failed={rubric.isError} loading={rubric.isPending} />
              {rubric.data && (
                <>
                  <p>Total : {rubric.data.totalPoints} points</p>
                  <ol>
                    {rubric.data.steps.map((step) => (
                      <li key={step.stepNumber}>
                        Critère {step.stepNumber} : {step.allocatedPoints}{" "}
                        {step.allocatedPoints === 1 ? "point" : "points"}
                      </li>
                    ))}
                  </ol>
                </>
              )}
            </div>
            <Practice
              key={id + ":" + exercise.data.version}
              exerciseId={id}
              version={exercise.data.version}
              renderMath={(value) => <MathContent>{value}</MathContent>}
            />
          </div>
        </>
      )}
    </section>
  );
}
