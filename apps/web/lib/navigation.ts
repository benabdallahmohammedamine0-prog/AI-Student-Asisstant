import {
  BookOpen,
  FileDown,
  Layers,
  LayoutDashboard,
  MessageCircleQuestion,
  Network,
  Settings,
  Sparkles,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import type { Dictionary } from "@/i18n/dictionaries";

type NavKey = Exclude<keyof Dictionary["nav"], "label" | "soon">;

export interface NavItem {
  key: NavKey;
  href: string; // relative to /{lang}
  icon: LucideIcon;
  /** false = module not built yet: shown with a "Soon" tag, not clickable. */
  available: boolean;
}

/** The 11 modules of spec §6 (Mind maps shown under Visual Learning). */
export const navItems: NavItem[] = [
  { key: "dashboard", href: "", icon: LayoutDashboard, available: true },
  { key: "courses", href: "/courses", icon: BookOpen, available: true },
  { key: "studio", href: "/summaries", icon: Sparkles, available: true },
  { key: "visual", href: "/visual", icon: Workflow, available: false },
  { key: "mindmaps", href: "/mind-maps", icon: Network, available: false },
  {
    key: "tutor",
    href: "/tutor",
    icon: MessageCircleQuestion,
    available: false,
  },
  { key: "practice", href: "/practice", icon: Layers, available: false },
  { key: "export", href: "/export", icon: FileDown, available: false },
  { key: "settings", href: "/settings", icon: Settings, available: true },
];
