import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "./session";

type Criterion = {
  stepNumber: number;
  allocatedPoints: number;
  obtainedScore: number;
  evidenceLines: number[];
  explanationLatex: string;
  verificationOutcome:
    | "EQUIVALENT"
    | "NOT_EQUIVALENT"
    | "INCONCLUSIVE"
    | "NOT_APPLICABLE";
  guidance?: string;
};
type Feedback = {
  revision: number;
  status: "SUBMITTED" | "PROCESSING" | "FLAGGED" | "GRADED";
  totalScore?: number;
  maxPossibleScore?: number;
  uncertaintyReasons?: string;
  sympyVerified?: boolean;
  criteria?: Criterion[];
  steps?: { lineNumber: number; workingLatex: string }[];
};
const outcomes = {
  EQUIVALENT: "Vérifié",
  NOT_EQUIVALENT: "Incorrect",
  INCONCLUSIVE: "À vérifier",
  NOT_APPLICABLE: "Vérification humaine",
};

export function FeedbackPanel({
  id,
  renderMath,
}: {
  id: string;
  renderMath: (text: string) => ReactNode;
}) {
  const [working, setWorking] = useState("");
  const [requestId, setRequestId] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const endpoint = `/submissions/${id}`;
  const feedback = useQuery({
    queryKey: ["feedback", id],
    queryFn: ({ signal }) =>
      api
        .get<Feedback>(endpoint + "/feedback", { signal })
        .then(({ data }) => data),
    refetchInterval: ({ state }) => {
      const status = state.data?.status;
      return state.status !== "error" &&
        (status === "SUBMITTED" ||
          status === "PROCESSING" ||
          (status === "FLAGGED" && state.dataUpdateCount < 5))
        ? 2000
        : false;
    },
  });
  const report = feedback.data;
  const provisional = report?.status === "FLAGGED";
  const lines = working
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  return (
    <section aria-label="Correction" className="feedback-panel">
      <h2>Correction</h2>
      {feedback.isError && (
        <>
          <p role="alert">La correction est temporairement indisponible.</p>
          <button type="button" onClick={() => void feedback.refetch()}>
            Actualiser
          </button>
        </>
      )}
      {(feedback.isPending ||
        report?.status === "SUBMITTED" ||
        report?.status === "PROCESSING") && (
        <p role="status">Correction en cours…</p>
      )}
      {(provisional || report?.status === "GRADED") && (
        <>
          <p role="status">
            {provisional ? "Résultat provisoire" : "Note finale"}
            {report.maxPossibleScore != null
              ? ` · ${report.totalScore} / ${report.maxPossibleScore}`
              : ""}
          </p>
          {report.uncertaintyReasons && <p>{report.uncertaintyReasons}</p>}
          {report.sympyVerified && <p>Vérifié symboliquement avec SymPy.</p>}
          {report.steps && report.steps.length > 0 && (
            <details>
              <summary>Démarche enregistrée</summary>
              <ol>
                {report.steps.map((step) => (
                  <li key={step.lineNumber}>{renderMath(step.workingLatex)}</li>
                ))}
              </ol>
            </details>
          )}
          {report.criteria?.map((criterion) => (
            <details key={criterion.stepNumber}>
              <summary>
                Critère {criterion.stepNumber} · {criterion.obtainedScore}/
                {criterion.allocatedPoints} ·{" "}
                {outcomes[criterion.verificationOutcome]}
              </summary>
              {criterion.guidance && renderMath(criterion.guidance)}
              {renderMath(criterion.explanationLatex)}
              {criterion.evidenceLines.length > 0 && (
                <p>
                  Lignes prises en compte : {criterion.evidenceLines.join(", ")}
                </p>
              )}
            </details>
          ))}
        </>
      )}
      {provisional && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            const token = requestId ?? crypto.randomUUID();
            setRequestId(token);
            setBusy(true);
            setFailed(false);
            void api
              .post(endpoint + "/clarifications", {
                requestId: token,
                expectedRevision: report.revision,
                steps: lines.map((workingLatex, index) => ({
                  lineNumber: index + 1,
                  workingLatex,
                })),
              })
              .then(() => {
                setWorking("");
                setRequestId(undefined);
                return feedback.refetch();
              })
              .catch(() => setFailed(true))
              .finally(() => setBusy(false));
          }}
        >
          <label>
            Démarche clarifiée
            <textarea
              rows={4}
              value={working}
              disabled={busy || !!requestId}
              onChange={(event) => setWorking(event.target.value)}
            />
          </label>
          <p>
            Pour un résultat exact, indiquez le numéro du critère, par exemple «
            Critère 1: 1/2 ».
          </p>
          {failed && (
            <p role="alert">
              Impossible de confirmer l’envoi. Réessayez ou actualisez.
            </p>
          )}
          <button
            disabled={
              busy ||
              !lines.length ||
              lines.length > 30 ||
              lines.some((line) => line.length > 1000)
            }
          >
            Envoyer la clarification
          </button>
          {failed && (
            <button
              type="button"
              onClick={() => {
                setRequestId(undefined);
                void feedback.refetch();
              }}
            >
              Actualiser
            </button>
          )}
        </form>
      )}
    </section>
  );
}
