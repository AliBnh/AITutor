import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { api } from "./session";
import { FeedbackPanel } from "./feedback";

export function Practice({
  exerciseId,
  version,
  renderMath,
}: {
  exerciseId: string;
  version: number;
  renderMath: (text: string) => ReactNode;
}) {
  const [attemptId] = useState(() => crypto.randomUUID());
  const [working, setWorking] = useState("");
  const [result, setResult] = useState<"SUBMITTED" | "SURRENDERED">();
  const [hint, setHint] = useState<{ level: number; hintLatex: string }>();
  const [solution, setSolution] = useState<string>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [pendingFinish, setPendingFinish] = useState<"submit" | "surrender">();
  const steps = working
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean)
    .map((workingLatex, index) => ({ lineNumber: index + 1, workingLatex }));
  const valid =
    steps.length <= 30 &&
    steps.every((line) => line.workingLatex.length <= 1000);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch {
      setError("L’action n’a pas pu aboutir. Vous pouvez réessayer.");
    } finally {
      setBusy(false);
    }
  }

  function finish(action: "submit" | "surrender") {
    setPendingFinish(action);
    void run(async () => {
      const response = await api.post(
        action === "submit" ? "/submissions" : "/submissions/surrender",
        { attemptId, exerciseId, exerciseVersion: version, steps },
      );
      setResult(response.data.status);
      setPendingFinish(undefined);
    });
  }

  return (
    <section aria-label="Votre démarche">
      <h2>Votre démarche</h2>
      <label htmlFor="working">Une étape par ligne (LaTeX)</label>
      <p className="hint">
        Vous pouvez préciser un résultat exact par critère, par exemple «
        Critère 1: 1/2 ».
      </p>
      <textarea
        id="working"
        rows={8}
        maxLength={30029}
        value={working}
        disabled={busy || !!result || !!pendingFinish}
        onChange={(event) => setWorking(event.target.value)}
      />
      {steps.length > 0 && (
        <ol aria-label="Aperçu de la démarche">
          {steps.map(({ lineNumber, workingLatex }) => (
            <li key={lineNumber}>{renderMath("$" + workingLatex + "$")}</li>
          ))}
        </ol>
      )}
      {!valid && <p role="alert">Maximum 30 étapes de 1 000 caractères.</p>}
      {error && <p role="alert">{error}</p>}
      {!result && (
        <>
          <button
            type="button"
            className="secondary"
            disabled={busy || !!pendingFinish || hint?.level === 3}
            onClick={() =>
              void run(async () => {
                const response = await api.post(
                  `/exercises/${exerciseId}/hints/next`,
                  {
                    attemptId,
                    exerciseVersion: version,
                    expectedLevel: hint?.level ?? 0,
                  },
                  { timeout: 50000 },
                );
                setHint(response.data);
              })
            }
          >
            Demander un indice
          </button>
          {hint && (
            <div aria-live="polite">
              Indice {hint.level}/3 {renderMath(hint.hintLatex)}
            </div>
          )}
          <button
            type="button"
            disabled={
              busy ||
              !valid ||
              steps.length === 0 ||
              pendingFinish === "surrender"
            }
            onClick={() => finish("submit")}
          >
            Envoyer ma démarche
          </button>
          {!confirm && (
            <button
              type="button"
              className="secondary"
              disabled={busy || !!pendingFinish}
              onClick={() => setConfirm(true)}
            >
              Abandonner
            </button>
          )}
          {confirm && (
            <div>
              <p>Abandonner cette tentative et débloquer le corrigé ?</p>
              <button
                type="button"
                disabled={busy || !valid || pendingFinish === "submit"}
                onClick={() => finish("surrender")}
              >
                Confirmer l’abandon
              </button>
              <button
                type="button"
                disabled={busy || !!pendingFinish}
                onClick={() => setConfirm(false)}
              >
                Continuer l’exercice
              </button>
            </div>
          )}
        </>
      )}
      {result && (
        <p role="status">
          {result !== "SURRENDERED"
            ? "Votre démarche est enregistrée."
            : "Tentative abandonnée."}
        </p>
      )}
      {result && result !== "SURRENDERED" && (
        <>
          <Link to={`/corrections/${attemptId}`}>
            Ouvrir la correction séparément
          </Link>
          <FeedbackPanel id={attemptId} renderMath={renderMath} />
        </>
      )}
      {result && !solution && (
        <button
          type="button"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              const response = await api.get(
                `/submissions/${attemptId}/solution`,
              );
              setSolution(response.data.solutionLatex);
            })
          }
        >
          Voir le corrigé
        </button>
      )}
      {solution && (
        <section aria-label="Corrigé">{renderMath(solution)}</section>
      )}
    </section>
  );
}
