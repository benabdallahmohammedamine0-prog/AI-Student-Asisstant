/**
 * Brand tokens for the mobile app.
 * Mirrors packages/shared/src/tokens.ts. The mobile app is kept out of the npm
 * workspaces (its React version differs from Next.js), so values are copied here;
 * see docs/decisions/0006-mobile-outside-workspaces.md.
 */
export const colors = {
  violet: "#6654D9",
  blue: "#3478F6",
  ink: "#17152B",
  paper: "#F6F5FB",
  white: "#FFFFFF",
  muted: "#615E7D",
  border: "#E4E2F0",
} as const;
