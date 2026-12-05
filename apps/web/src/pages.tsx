import axios from "axios";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Link, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { z } from "zod";
import { useAuthStore } from "./session";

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
    <section className="panel">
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
        {create && <p className="hint">Au moins 12 caractÃ¨res.</p>}
        {(message || Object.keys(formState.errors).length > 0) && (
          <p className="error" role="alert">
            {message || t("invalid")}
          </p>
        )}
        <button disabled={formState.isSubmitting}>
          {t(
            formState.isSubmitting ? "loading" : create ? "register" : "login",
          )}
        </button>
      </form>
      <Link to={create ? "/connexion" : "/inscription"}>
        {t(create ? "login" : "register")}
      </Link>
    </section>
  );
}

export function AccountPage() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);
  return (
    <section className="panel">
      <h1>{t("account")}</h1>
      <p>Bonjour {user?.firstName}.</p>
      <p>
        <Link to="/programme">Consulter le programme</Link>
      </p>
      <button
        onClick={() =>
          void logout().catch(() => window.alert(t("unavailable")))
        }
      >
        {t("logout")}
      </button>
    </section>
  );
}
