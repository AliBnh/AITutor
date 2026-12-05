import { lazy, Suspense, useEffect, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  Navigate,
  NavLink,
  Outlet,
  Route,
  Routes,
} from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { useAuthStore } from "./session";
import { Landing } from "./landing";
import "./i18n";
import "./style.css";

const AuthPage = lazy(() =>
  import("./pages").then((module) => ({ default: module.AuthPage })),
);
const AccountPage = lazy(() =>
  import("./pages").then((module) => ({ default: module.AccountPage })),
);
const ManagementPage = lazy(() =>
  import("./management").then((module) => ({ default: module.ManagementPage })),
);
const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, gcTime: 300_000, retry: 1 } },
});

function Guard({
  children,
  privatePage = false,
}: {
  children: ReactNode;
  privatePage?: boolean;
}) {
  const { t } = useTranslation();
  const { user, ready } = useAuthStore();
  if (!ready) return <p role="status">{t("restore")}</p>;
  if (privatePage && !user) return <Navigate to="/connexion" replace />;
  if (!privatePage && user) return <Navigate to="/espace" replace />;
  return children;
}

function Layout() {
  const { t } = useTranslation();
  const user = useAuthStore((state) => state.user);
  const [online, setOnline] = useState(navigator.onLine);
  useEffect(() => {
    void useAuthStore.getState().refreshToken();
    const update = () => {
      setOnline(navigator.onLine);
      if (navigator.onLine) void useAuthStore.getState().refreshToken();
    };
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);
  return (
    <>
      <a className="skip-link" href="#main-content">
        Aller au contenu
      </a>
      <header className="site-header">
        <Link to="/" className="brand">
          <span aria-hidden className="brand-symbol">
            ƒ
          </span>
          AITutor
        </Link>
        <nav aria-label="Navigation principale">
          {user ? (
            <>
              <NavLink to="/espace">Mon espace</NavLink>
              <NavLink to="/programme">Programme</NavLink>
              {user.roles.some(
                (role) => role === "ADMIN" || role === "PROFESSOR",
              ) && <NavLink to="/gestion">Gestion</NavLink>}
            </>
          ) : (
            <>
              <NavLink to="/connexion">Connexion</NavLink>
              <NavLink className="button" to="/inscription">
                Créer un compte
              </NavLink>
            </>
          )}
        </nav>
      </header>
      <main id="main-content">
        {online ? (
          <Suspense fallback={<p role="status">{t("loading")}</p>}>
            <Outlet />
          </Suspense>
        ) : (
          <p className="panel" role="status">
            {t("offline")}
          </p>
        )}
      </main>
    </>
  );
}
const CurriculumPage = lazy(() =>
  import("./curriculum").then((module) => ({ default: module.CurriculumPage })),
);
const SkillPage = lazy(() =>
  import("./curriculum").then((module) => ({ default: module.SkillPage })),
);
const ExercisePage = lazy(() =>
  import("./curriculum").then((module) => ({ default: module.ExercisePage })),
);
const SubmissionResultPage = lazy(() =>
  import("./curriculum").then((module) => ({
    default: module.SubmissionResultPage,
  })),
);
const root = document.getElementById("root");
if (!root) throw new Error("Missing root element");
createRoot(root).render(
  <QueryClientProvider client={queryClient}>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Landing />} />
          <Route
            path="connexion"
            element={
              <Guard>
                <AuthPage key="login" create={false} />
              </Guard>
            }
          />
          <Route
            path="inscription"
            element={
              <Guard>
                <AuthPage key="register" create />
              </Guard>
            }
          />
          <Route
            path="espace"
            element={
              <Guard privatePage>
                <AccountPage />
              </Guard>
            }
          />
          <Route
            path="gestion"
            element={
              <Guard privatePage>
                <ManagementPage />
              </Guard>
            }
          />
          <Route
            path="programme"
            element={
              <Guard privatePage>
                <CurriculumPage />
              </Guard>
            }
          />
          <Route
            path="programme/competences/:id"
            element={
              <Guard privatePage>
                <SkillPage />
              </Guard>
            }
          />
          <Route
            path="corrections/:id"
            element={
              <Guard privatePage>
                <SubmissionResultPage />
              </Guard>
            }
          />
          <Route
            path="programme/exercices/:id"
            element={
              <Guard privatePage>
                <ExercisePage />
              </Guard>
            }
          />
          <Route path="*" element={<Navigate to="/connexion" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </QueryClientProvider>,
);
