import axios from "axios";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { z } from "zod";
import { api, useAuthStore } from "./session";
import { Landing } from "./landing";
import { useQuery } from "@tanstack/react-query";

const credentials = z.object({
  email: z.string().email().max(255),
  password: z.string().min(1).max(72),
});
const registration = credentials.extend({
  firstName: z.string().trim().min(1).max(100),
  lastName: z.string().trim().min(1).max(100),
  password: z
    .string()
    .min(12)
    .refine((value) => new TextEncoder().encode(value).length <= 72),
});
type Form = z.infer<typeof credentials> & Partial<z.infer<typeof registration>>;

export function AuthPage({ create }: { create: boolean }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [message, setMessage] = useState("");
  const { register, handleSubmit, formState } = useForm<Form>({
    resolver: zodResolver(create ? registration : credentials),
  });
  const submit = handleSubmit(async (form) => {
    setMessage("");
    try {
      const { login, register } = useAuthStore.getState();
      if (create) await register(registration.parse(form));
      else await login(credentials.parse(form));
      navigate("/espace", { replace: true });
    } catch (error) {
      const status = axios.isAxiosError(error)
        ? error.response?.status
        : undefined;
      setMessage(
        t(
          status === 409
            ? "duplicate"
            : status === 401
              ? "credentials"
              : status === 403
                ? "suspended"
                : status === 429
                  ? "throttle"
                  : status === 400 || status === 422
                    ? "invalid"
                    : "unavailable",
        ),
      );
    }
  });
  return (
    <div className="auth-layout">
      <section className="panel auth-panel">
        <p className="eyebrow">Votre espace de travail</p>
        <h1>{t(create ? "register" : "login")}</h1>
        <form onSubmit={submit} noValidate>
          {create && (
            <div className="names">
              <label>
                {t("firstName")}
                <input autoComplete="given-name" {...register("firstName")} />
              </label>
              <label>
                {t("lastName")}
                <input autoComplete="family-name" {...register("lastName")} />
              </label>
            </div>
          )}
          <label>
            {t("email")}
            <input type="email" autoComplete="email" {...register("email")} />
          </label>
          <label>
            {t("password")}
            <input
              type="password"
              autoComplete={create ? "new-password" : "current-password"}
              {...register("password")}
            />
          </label>
          {create && <p className="hint">Au moins 12 caractères.</p>}
          {(message || Object.keys(formState.errors).length > 0) && (
            <p className="error" role="alert">
              {message || t("invalid")}
            </p>
          )}
          <button disabled={formState.isSubmitting}>
            {t(
              formState.isSubmitting
                ? "loading"
                : create
                  ? "register"
                  : "login",
            )}
          </button>
        </form>
        <Link to={create ? "/connexion" : "/inscription"}>
          {t(create ? "login" : "register")}
        </Link>
      </section>
      <Landing compact />
    </div>
  );
}

export function AccountPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  const [error, setError] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const chapters = useQuery({
    queryKey: ["chapters"],
    queryFn: () =>
      api
        .get<
          {
            id: string;
            title: string;
            skills: { id: string; inProgram: boolean }[];
          }[]
        >("/curriculum/chapters")
        .then(({ data }) => data),
  });
  const featured = chapters.data
    ?.filter((chapter) => chapter.skills.some((skill) => skill.inProgram))
    .slice(0, 6);
  return (
    <section className="dashboard">
      <div className="dashboard-hero">
        <p className="eyebrow">Mathématiques · Tronc commun BIOF</p>
        <h1>Bonjour {user?.firstName}.</h1>
        <p>
          Choisissez un chapitre, lisez un exemple corrigé, puis essayez un
          exercice à votre rythme.
        </p>
        <Link className="button" to="/programme">
          Consulter le programme
        </Link>
      </div>
      {featured && featured.length > 0 && (
        <section className="dashboard-library">
          <h2>Choisir un chapitre</h2>
          <ul className="dashboard-chapters">
            {featured.map((chapter) => {
              const skill = chapter.skills.find((item) => item.inProgram);
              if (!skill) return null;
              const link = `/programme/competences/${skill.id}`;
              return (
                <li key={chapter.id}>
                  <h3>{chapter.title}</h3>
                  <div className="chapter-links">
                    <Link to={link}>Cours</Link>
                    <Link to={link + "?section=exercices"}>Exercices</Link>
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      <div className="profile-panel">
        <h2>Compte</h2>
        <p>
          {user?.firstName} {user?.lastName}
        </p>
        {error && (
          <p className="error" role="alert">
            {t("unavailable")}
          </p>
        )}
        <button
          className="secondary"
          onClick={() => void logout().catch(() => setError(true))}
        >
          {t("logout")}
        </button>
        <details className="account-privacy">
          <summary>Confidentialité du compte</summary>
          <p>La suppression anonymise le profil et ferme votre session.</p>
          {!confirm ? (
            <button className="secondary" onClick={() => setConfirm(true)}>
              Supprimer mon compte
            </button>
          ) : (
            <div className="hero-actions">
              <button
                disabled={deleting}
                onClick={() => {
                  setDeleting(true);
                  setError(false);
                  void api
                    .delete("/users/me")
                    .then(() => logout())
                    .catch(() => setError(true))
                    .finally(() => setDeleting(false));
                }}
              >
                Confirmer la suppression
              </button>
              <button
                className="secondary"
                disabled={deleting}
                onClick={() => setConfirm(false)}
              >
                Annuler
              </button>
            </div>
          )}
        </details>
      </div>
    </section>
  );
}
