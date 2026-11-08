/**
 * Simulated third-party integrations (Google Sheets/Drive, Dropbox, OneDrive,
 * Notion, Slack) are UI mock-ups: they need a backend for OAuth and delivery
 * before they can be real. They are hidden unless explicitly enabled:
 *
 *   NEXT_PUBLIC_SIMULATED_INTEGRATIONS=true npm run dev
 */
export const SIMULATED_INTEGRATIONS = process.env.NEXT_PUBLIC_SIMULATED_INTEGRATIONS === "true";
