/**
 * VISUAL PREVIEW ONLY — not application data.
 *
 * Realistic sample content used to show what the dashboard looks like before
 * the backend features exist (spec §14, "first visual result"). Nothing here is
 * read from or written to the API. Delete this file once Phase 3 ships real data.
 */
import type { ContentBlock, LanguageCode } from "@ai-study/shared";

export type PreviewCourseStatus = "uploaded" | "processing" | "ready" | "failed";

export interface PreviewCourse {
  id: string;
  title: string;
  subject: string;
  pages: number;
  status: PreviewCourseStatus;
  progress?: number;
  summaryLanguage: LanguageCode;
  updatedAt: string; // fixed ISO dates: no clock reads during prerendering
}

export const previewUser = { name: "Amin", initials: "A" };

export const previewQuota = { used: 74, limit: 200 };

export const previewCourses: PreviewCourse[] = [
  {
    id: "osi",
    title: "Réseaux — le modèle OSI",
    subject: "Informatique",
    pages: 42,
    status: "ready",
    summaryLanguage: "fr",
    updatedAt: "2026-12-11T18:20:00Z",
  },
  {
    id: "integrals",
    title: "Analyse 2 — intégrales généralisées",
    subject: "Mathématiques",
    pages: 36,
    status: "processing",
    progress: 64,
    summaryLanguage: "ar",
    updatedAt: "2026-12-12T09:05:00Z",
  },
  {
    id: "elasticity",
    title: "Microéconomie — élasticités",
    subject: "Économie",
    pages: 28,
    status: "ready",
    summaryLanguage: "en",
    updatedAt: "2026-12-08T14:40:00Z",
  },
  {
    id: "mitosis",
    title: "Biologie cellulaire — la mitose (scan)",
    subject: "Sciences",
    pages: 19,
    status: "failed",
    summaryLanguage: "fr",
    updatedAt: "2026-12-06T10:15:00Z",
  },
];

/** Excerpt of the OSI summary, in the spec §6.4 block format. */
export const previewTrace = {
  courseTitle: "Réseaux — le modèle OSI",
  chapter: "Chapitre 3 · Couche transport",
  page: 12,
  blocks: [
    {
      id: "b12",
      type: "definition",
      origin: "document",
      text: "La couche transport (couche 4) assure une communication de bout en bout fiable entre deux applications : segmentation, contrôle de flux et reprise des erreurs.",
      citations: [{ page: 12, chunkId: "c_0451", bbox: [56, 118, 540, 196] }],
    },
    {
      id: "b13",
      type: "key_concept",
      origin: "document",
      text: "TCP est orienté connexion (poignée de main en trois temps) ; UDP envoie sans connexion, plus vite mais sans garantie de livraison.",
      citations: [{ page: 12, chunkId: "c_0453", bbox: [56, 300, 540, 372] }],
    },
    {
      id: "b14",
      type: "example",
      origin: "ai_supplement",
      text: "Exemple : un appel vidéo utilise UDP, car une image perdue compte moins qu'un retard ; un téléchargement utilise TCP, car chaque octet doit arriver.",
      citations: [],
    },
  ] satisfies ContentBlock[],
};
