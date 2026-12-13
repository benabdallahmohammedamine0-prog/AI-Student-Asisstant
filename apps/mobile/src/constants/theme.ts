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
  course: "#4F46E5",
  courseBg: "#E0E7FF",
  ai: "#9333EA",
  aiBg: "#F3E8FF",
  success: "#1F8A5B",
  successBg: "#E3F4EC",
  danger: "#C2362F",
  dangerBg: "#FBE7E6",
  warningBg: "#FFF4D6",
  warning: "#8A6100",
} as const;
