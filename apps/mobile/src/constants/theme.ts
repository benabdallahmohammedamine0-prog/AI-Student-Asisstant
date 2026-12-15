/**
 * "Cahier" tokens for the mobile app (docs/decisions/0016-visual-identity-cahier.md).
 * Same values as the web theme (apps/web/app/globals.css). The mobile app is kept out
 * of the npm workspaces (its React version differs from Next.js), so values are
 * copied here; see docs/decisions/0006-mobile-outside-workspaces.md.
 *
 * Ink blue = actions and what comes from the course (pen). Pencil = AI supplements.
 * Highlighter = the cited passage and key points only. Red = the margin rule.
 */
export const colors = {
  primary: "#1B3FA0", // ink blue: buttons, links, "from the course"
  ink: "#16213E", // text
  paper: "#FBFCFF",
  white: "#FFFFFF",
  muted: "#4A5578",
  border: "#D9E0EF",
  course: "#1B3FA0",
  courseBg: "#E8EEFB",
  ai: "#5B6478", // pencil
  aiBg: "#EEF0F4",
  highlight: "#FFE66B",
  highlightSoft: "#FFF6C7",
  margin: "#E5484D",
  success: "#1F7A4F",
  successBg: "#E3F3EA",
  danger: "#C9363B",
  dangerBg: "#FBE8E8",
  warningBg: "#FFF6C7",
  warning: "#7A5200",
} as const;

/** Heading face, loaded in app/_layout.tsx. Arabic text falls back to the system font. */
export const fonts = {
  heading: "BricolageGrotesque_700Bold",
  headingMedium: "BricolageGrotesque_600SemiBold",
} as const;
