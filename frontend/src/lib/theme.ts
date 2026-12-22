export const THEME_STORAGE_KEY = "eaudeprice-theme";

/**
 * Runs in the page head, before anything is drawn, so a dark page never flashes white.
 * It uses the saved choice, or the device setting on a first visit. Storage can be blocked
 * by the browser, and then the device setting still applies.
 */
export const THEME_SCRIPT = `
var saved = null;
try { saved = localStorage.getItem("${THEME_STORAGE_KEY}"); } catch (e) {}
document.documentElement.dataset.theme =
  saved === "dark" || saved === "light" ? saved
  : matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
`;
