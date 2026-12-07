import { useRef, useState, type ReactNode } from "react";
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
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const mathKeys: Array<{ label: string; insert: string; title: string }> = [
    { label: "a/b", insert: "\\frac{}{}", title: "Fraction" },
    { label: "x²", insert: "^2", title: "Carré" },
    { label: "xⁿ", insert: "^{}", title: "Puissance" },
    { label: "√", insert: "\\sqrt{}", title: "Racine carrée" },
    { label: "×", insert: "\\times ", title: "Multiplication" },
    { label: "÷", insert: "\\div ", title: "Division" },
    { label: "±", insert: "\\pm ", title: "Plus ou moins" },
    { label: "≤", insert: "\\le ", title: "Inférieur ou égal" },
    { label: "≥", insert: "\\ge ", title: "Supérieur ou égal" },
    { label: "≠", insert: "\\neq ", title: "Différent" },
    { label: "π", insert: "\\pi ", title: "Pi" },
    { label: "∈", insert: "\\in ", title: "Appartient à" },
    { label: "∪", insert: "\\cup ", title: "Union" },
    { label: "→", insert: "\\Rightarrow ", title: "Implique" },
  ];

  function insertSymbol(snippet: string) {
    const el = textareaRef.current;
    if (!el) {
      setWorking((prev) => prev + snippet);
      return;
    }
    const start = el.selectionStart ?? working.length;
    const end = el.selectionEnd ?? working.length;
    const next = working.slice(0, start) + snippet + working.slice(end);
    setWorking(next);
    const cursorPos = snippet.includes("{}")
      ? start + snippet.indexOf("{}") + 1
      : start + snippet.length;
    requestAnimationFrame(() => {
      el.focus();
      el.setSelectionRange(cursorPos, cursorPos);
    });
  }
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
      <label htmlFor="working">Votre démarche (une étape par ligne)</label>
      <p className="hint">
        Écrivez vos calculs normalement ou utilisez les boutons ci-dessous. Vous
        pouvez préciser un critère, par exemple « Critère 1: 1/2 ».
      </p>
      <div
        role="toolbar"
        aria-label="Clavier mathématique"
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "0.35rem",
          marginBottom: "0.5rem",
        }}
      >
        {mathKeys.map((key) => (
          <button
            key={key.label}
            type="button"
            className="secondary"
            title={key.title}
            aria-label={key.title}
            disabled={busy || !!result || !!pendingFinish}
            onClick={() => insertSymbol(key.insert)}
            style={{ padding: "0.25rem 0.55rem", fontSize: "0.95rem" }}
          >
            {key.label}
          </button>
        ))}
      </div>
      <textarea
        ref={textareaRef}
        id="working"
        rows={8}
        maxLength={30029}
        placeholder="Ex : x^2 - 9 = (x - 3)(x + 3)"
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
