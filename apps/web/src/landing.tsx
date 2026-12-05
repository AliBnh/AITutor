import { Link } from "react-router-dom";
import { useAuthStore } from "./session";

export function Landing({ compact = false }: { compact?: boolean }) {
  const signedIn = useAuthStore((state) => Boolean(state.user));
  const Heading = compact ? "h2" : "h1";
  return (
    <section className={compact ? "auth-story" : "landing"}>
      <div className="landing-copy">
        <p className="eyebrow">Mathématiques · Tronc commun BIOF</p>
        <Heading>
          Comprendre les maths, <em>une étape à la fois.</em>
        </Heading>
        <p>
          Retrouvez votre cours, exercez-vous et obtenez un indice quand vous en
          avez besoin.
        </p>
        {!compact && (
          <div className="hero-actions">
            <Link
              className="button"
              to={signedIn ? "/programme" : "/inscription"}
            >
              {signedIn ? "Ouvrir le programme" : "Commencer à apprendre"}{" "}
              <span aria-hidden>↗</span>
            </Link>
            {!signedIn && <Link to="/connexion">J’ai déjà un compte</Link>}
          </div>
        )}
      </div>
      <div className="math-board">
        <div className="board-heading">
          <span>Exemple de démarche</span>
          <span>Polynômes</span>
        </div>
        <p>Factoriser une expression</p>
        <div className="board-equation">x² − 9</div>
        <div className="board-hint">
          <b>Indice</b>
          <span>Reconnaissez une différence de deux carrés.</span>
        </div>
        <div className="board-equation board-result">(x − 3)(x + 3)</div>
      </div>
    </section>
  );
}
