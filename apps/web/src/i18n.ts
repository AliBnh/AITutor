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
        register: "CrÃ©er un compte",
        logout: "Se dÃ©connecter",
        email: "Adresse e-mail",
        password: "Mot de passe",
        firstName: "PrÃ©nom",
        lastName: "Nom",
        loading: "Chargementâ€¦",
        offline:
          "Vous Ãªtes hors ligne. Reconnectez-vous pour accÃ©der Ã  votre compte.",
        invalid: "VÃ©rifiez les informations saisies.",
        unavailable:
          "Le service est indisponible. RÃ©essayez dans un instant.",
        credentials: "Lâ€™adresse e-mail ou le mot de passe est incorrect.",
        duplicate: "Cette adresse est dÃ©jÃ  utilisÃ©e.",
        suspended: "Ce compte ne peut pas se connecter.",
        throttle: "Trop de tentatives. RÃ©essayez dans un instant.",
        account: "Mon espace",
        restore: "Connexion Ã  votre espaceâ€¦",
      },
    },
  },
});
