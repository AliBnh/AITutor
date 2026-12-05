import { useState } from "react";
import axios from "axios";
import { api, useAuthStore } from "./session";

type Operation = {
  name: string;
  path: string;
  method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  sample?: object;
};

const accountActions: Operation[] = [
  {
    name: "Créer un compte",
    path: "/admin/users",
    method: "POST",
    sample: {
      firstName: "",
      lastName: "",
      email: "",
      password: "",
      roles: ["STUDENT"],
    },
  },
  {
    name: "Modifier les rôles",
    path: "/admin/users/{id}/roles",
    method: "PUT",
    sample: { roles: ["STUDENT"] },
  },
  {
    name: "Suspendre ou réactiver",
    path: "/admin/users/{id}/suspension",
    method: "PUT",
    sample: { suspended: true, reason: "" },
  },
];

const exercise = {
  version: 0,
  title: "",
  statementLatex: "",
  solutionLatex: "",
  difficulty: "FOUNDATIONAL",
  skills: [""],
  totalPoints: "1",
  criteria: [{ points: "1", guidance: "" }],
};
const professorActions: Operation[] = [
  {
    name: "Créer un chapitre",
    path: "/admin/chapters",
    method: "POST",
    sample: { title: "", semester: 1, orderIndex: 1, skillIds: [""] },
  },
  {
    name: "Modifier une compétence",
    path: "/admin/skills/{id}",
    method: "PATCH",
    sample: { version: 0, name: "", inProgram: true },
  },
  {
    name: "Enregistrer un cours",
    path: "/admin/skills/{id}/summary",
    method: "PUT",
    sample: { version: 0, conceptSummaryLatex: "" },
  },
  {
    name: "Ajouter un prérequis",
    path: "/admin/skills/{id}/prerequisites",
    method: "POST",
    sample: { version: 0, prerequisiteId: "" },
  },
  {
    name: "Retirer un prérequis",
    path: "/admin/skills/{id}/prerequisites/{prerequisite}?version={version}",
    method: "DELETE",
  },
  {
    name: "Créer un exercice",
    path: "/admin/exercises",
    method: "POST",
    sample: exercise,
  },
  {
    name: "Réviser un exercice",
    path: "/admin/exercises/{id}",
    method: "PUT",
    sample: { ...exercise, version: 1 },
  },
  {
    name: "Remplacer un barème",
    path: "/admin/exercises/{id}/rubric",
    method: "POST",
    sample: { version: 1, totalPoints: "1", criteria: exercise.criteria },
  },
  {
    name: "Modifier un critère",
    path: "/admin/exercises/{id}/rubric/steps/{step}",
    method: "PUT",
    sample: { version: 1, criterion: exercise.criteria[0] },
  },
  {
    name: "Retirer un exercice",
    path: "/admin/exercises/{id}?version={version}",
    method: "DELETE",
  },
  {
    name: "Consulter une correction provisoire",
    path: "/submissions/{id}/review",
    method: "GET",
  },
  {
    name: "Valider une correction",
    path: "/submissions/{id}/review",
    method: "POST",
    sample: {
      expectedRevision: 1,
      marks: [
        { stepNumber: 1, score: "0", evidenceLines: [], justification: "" },
      ],
    },
  },
];
const parameterLabels: Record<string, string> = {
  id: "Identifiant",
  prerequisite: "Identifiant du prérequis",
  version: "Version",
  step: "Numéro du critère",
};

function ActionForm({ action }: { action: Operation }) {
  const [payload, setPayload] = useState(
    () => JSON.stringify(action.sample, null, 2) ?? "",
  );
  const [status, setStatus] = useState("");
  const [reviewContext, setReviewContext] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const createsAccount = action.path === "/admin/users";
  const parameters = Array.from(
    action.path.matchAll(/\{(\w+)\}/g),
    (match) => match[1] ?? "",
  );
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        let data: unknown;
        setError("");
        setStatus("");
        setReviewContext("");
        try {
          data = createsAccount
            ? {
                firstName: form.get("firstName"),
                lastName: form.get("lastName"),
                email: form.get("email"),
                password: form.get("password"),
                roles: form.getAll("roles"),
              }
            : action.sample
              ? JSON.parse(payload)
              : undefined;
        } catch {
          setError("Vérifiez la syntaxe JSON.");
          return;
        }
        const url = action.path.replace(/\{(\w+)\}/g, (_, name: string) =>
          encodeURIComponent(String(form.get(name)).trim()),
        );
        setBusy(true);
        const submittedForm = event.currentTarget;
        void api
          .request({ url, method: action.method, data })
          .then(({ data }) => {
            if (action.method === "GET")
              setReviewContext(JSON.stringify(data, null, 2));
            const result = [data?.id, data?.version, data?.validation].filter(
              (value) => value !== undefined,
            );
            setStatus(
              result.length
                ? "Enregistré · " + result.join(" · ")
                : "Modifications enregistrées.",
            );
            if (createsAccount) submittedForm.reset();
          })
          .catch((reason: unknown) => {
            const code = axios.isAxiosError(reason)
              ? reason.response?.status
              : undefined;
            setError(
              code === 409
                ? "Révision obsolète ou valeur déjà utilisée."
                : code === 403
                  ? "Accès refusé."
                  : code === 404
                    ? "Élément introuvable."
                    : code === 422 || code === 400
                      ? "Vérifiez les champs et les valeurs."
                      : "Service indisponible. Réessayez.",
            );
          })
          .finally(() => setBusy(false));
      }}
    >
      {parameters.map((key) => (
        <label key={key}>
          {parameterLabels[key]}
          <input
            name={key}
            required
            type={key === "version" || key === "step" ? "number" : "text"}
            disabled={busy}
          />
        </label>
      ))}
      {createsAccount && (
        <>
          <div className="names">
            <label>
              Prénom
              <input
                name="firstName"
                required
                maxLength={100}
                disabled={busy}
              />
            </label>
            <label>
              Nom
              <input name="lastName" required maxLength={100} disabled={busy} />
            </label>
          </div>
          <label>
            Adresse e-mail
            <input
              name="email"
              type="email"
              required
              maxLength={255}
              disabled={busy}
            />
          </label>
          <label>
            Mot de passe temporaire
            <input
              name="password"
              type="password"
              autoComplete="new-password"
              required
              minLength={12}
              maxLength={72}
              disabled={busy}
            />
          </label>
          <label>
            Rôle initial
            <select name="roles" disabled={busy}>
              <option value="STUDENT">Élève</option>
              <option value="PROFESSOR">Professeur</option>
              <option value="ADMIN">Administrateur</option>
            </select>
          </label>
        </>
      )}
      {action.sample && !createsAccount && (
        <label>
          Données JSON
          <textarea
            spellCheck={false}
            rows={8}
            value={payload}
            onChange={(event) => setPayload(event.target.value)}
            disabled={busy}
          />
        </label>
      )}
      {action.method === "DELETE" && (
        <label className="scope-option">
          <input type="checkbox" required /> Confirmer le retrait
        </label>
      )}
      <button disabled={busy}>{busy ? "Enregistrement…" : action.name}</button>
      {status && <p role="status">{status}</p>}
      {reviewContext && (
        <label>
          Contexte de correction
          <textarea rows={12} readOnly value={reviewContext} />
        </label>
      )}
      {error && <p role="alert">{error}</p>}
    </form>
  );
}

export function ManagementPage() {
  const roles = useAuthStore((state) => state.user?.roles) ?? [];
  const actions = [
    ...(roles.includes("ADMIN") ? accountActions : []),
    ...(roles.includes("PROFESSOR") ? professorActions : []),
  ];
  const [index, select] = useState(0);
  const action = actions[index] ?? actions[0];
  return (
    <section className="catalogue">
      <h1>Gestion</h1>
      {action ? (
        <div className="panel management-panel">
          <label>
            Opération
            <select
              value={index}
              onChange={(event) => select(Number(event.target.value))}
            >
              {actions.map((entry, key) => (
                <option key={entry.name} value={key}>
                  {entry.name}
                </option>
              ))}
            </select>
          </label>
          <ActionForm key={action.name} action={action} />
        </div>
      ) : (
        <p role="alert">Ce compte n’a pas accès à la gestion.</p>
      )}
    </section>
  );
}
