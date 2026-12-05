import i18next from "i18next";
import { initReactI18next } from "react-i18next";
void i18next.use(initReactI18next).init({
  lng: "fr",
  fallbackLng: "fr",
  interpolation: { escapeValue: false },
  resources: {
    fr: {
      translation: {
        login: "Se connecter",
        register: "Créer un compte",
        logout: "Se déconnecter",
        email: "Adresse e-mail",
        password: "Mot de passe",
        firstName: "Prénom",
        lastName: "Nom",
        loading: "Chargement…",
        offline:
          "Vous êtes hors ligne. Reconnectez-vous pour accéder à votre compte.",
        invalid: "Vérifiez les informations saisies.",
        unavailable: "Le service est indisponible. Réessayez dans un instant.",
        credentials: "L’adresse e-mail ou le mot de passe est incorrect.",
        duplicate: "Cette adresse est déjà utilisée.",
        suspended: "Ce compte ne peut pas se connecter.",
        throttle: "Trop de tentatives. Réessayez dans un instant.",
        account: "Mon espace",
        restore: "Connexion à votre espace…",
      },
    },
  },
});
