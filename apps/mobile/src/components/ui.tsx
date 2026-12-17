/** Small building blocks shared by the screens. */
import type { ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  type PressableProps,
  ScrollView,
  StyleSheet,
  Text,
  type TextProps,
  View,
  type ViewStyle,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { colors, fonts } from "@/constants/theme";
import { useSession } from "@/lib/session";
import type { Lang } from "@/lib/types";

/** A scrolling page whose layout follows the app language (RTL for Arabic). */
export function Screen({ children, scroll = true }: { children: ReactNode; scroll?: boolean }) {
  const { rtl } = useSession();
  const direction: ViewStyle = { direction: rtl ? "rtl" : "ltr" };
  // Extra room on the margin side so text never touches the red rule.
  const gutter: ViewStyle = rtl ? { paddingRight: 28 } : { paddingLeft: 28 };
  return (
    <SafeAreaView edges={["bottom", "left", "right"]} style={[styles.safe, direction]}>
      {/* Notebook margin rule on the side where lines start: the right in Arabic.
          Placed with left/right because react-native-web does not flip "start"
          for a style-level direction. */}
      <View pointerEvents="none" style={[styles.margin, rtl ? { right: 12 } : { left: 12 }]} />
      {scroll ? (
        <ScrollView contentContainerStyle={[styles.content, gutter]} keyboardShouldPersistTaps="handled">
          {children}
        </ScrollView>
      ) : (
        <View style={[styles.content, gutter, { flex: 1 }]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

/** Text whose direction follows its own content (Arabic summary in a French app…). */
export function T({ style, ...props }: TextProps) {
  return <Text {...props} style={[styles.text, style]} />;
}

export function Title({ children }: { children: ReactNode }) {
  const { rtl } = useSession();
  return (
    <T accessibilityRole="header" style={[styles.title, !rtl && { fontFamily: fonts.heading }]}>
      {children}
    </T>
  );
}

export function Muted({ children }: { children: ReactNode }) {
  return <T style={styles.muted}>{children}</T>;
}

export function Button({
  label,
  onPress,
  disabled,
  variant = "primary",
  busy,
  ...rest
}: {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  busy?: boolean;
  variant?: "primary" | "outline" | "ghost";
} & Omit<PressableProps, "onPress" | "disabled">) {
  const off = disabled || busy;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off, busy: !!busy }}
      onPress={onPress}
      disabled={off}
      style={({ pressed }) => [
        styles.button,
        variant === "primary" && styles.primary,
        variant === "outline" && styles.outline,
        variant === "ghost" && styles.ghost,
        off && { opacity: 0.5 },
        pressed && { opacity: 0.8 },
      ]}
      {...rest}
    >
      {busy && <ActivityIndicator color={variant === "primary" ? colors.white : colors.primary} />}
      <Text style={[styles.buttonText, variant !== "primary" && { color: colors.primary }]}>{label}</Text>
    </Pressable>
  );
}

/**
 * Layout of a content block (summary or tutor answer) by the language of its text, not
 * the app: the rule sits where its lines start (the right in Arabic). Physical sides,
 * because react-native-web does not flip "start" for a style-level direction.
 */
export function blockSide(rtl: boolean, rule: number, color: string): ViewStyle {
  return rtl
    ? { direction: "rtl", borderRightWidth: rule, borderRightColor: color, paddingRight: 12 }
    : { direction: "ltr", borderLeftWidth: rule, borderLeftColor: color, paddingLeft: 12 };
}

/**
 * Text of generated content, written in `lang` whatever the app language. Without it the
 * browser guesses the direction from the first letter, so an Arabic sentence starting
 * with "TCP" was laid out left to right. react-native-web sets `dir` from `lang` (a prop
 * missing from React Native's types); native apps use `writingDirection`.
 */
export function ContentText({ lang, style, ...props }: TextProps & { lang: Lang }) {
  const web = { lang } as object;
  return (
    <T {...props} {...web} style={[{ writingDirection: lang === "ar" ? "rtl" : "ltr" }, style]} />
  );
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle | ViewStyle[] }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

/**
 * Small label. course = ink (from the PDF), ai = pencil (AI supplement),
 * page = a page reference boxed in ink, neutral = plain metadata.
 */
export function Pill({
  label,
  tone,
  onPress,
  accessibilityLabel,
}: {
  label: string;
  tone: "course" | "ai" | "page" | "neutral";
  /** Makes the pill a link (a cited page opens the PDF at the passage). */
  onPress?: () => void;
  accessibilityLabel?: string;
}) {
  const palette =
    tone === "course"
      ? { color: colors.course, backgroundColor: colors.courseBg, borderColor: colors.courseBg }
      : tone === "ai"
        ? { color: colors.ai, backgroundColor: colors.aiBg, borderColor: colors.ai, borderStyle: "dashed" as const }
        : tone === "page"
          ? { color: colors.course, backgroundColor: colors.white, borderColor: colors.course }
          : { color: colors.muted, backgroundColor: colors.aiBg, borderColor: colors.aiBg };
  const pill = <Text style={[styles.pill, palette]}>{label}</Text>;
  if (!onPress) return pill;
  return (
    <Pressable
      accessibilityRole="link"
      accessibilityLabel={accessibilityLabel ?? label}
      onPress={onPress}
      hitSlop={8}
      style={({ pressed }) => pressed && { opacity: 0.6 }}
    >
      {pill}
    </Pressable>
  );
}

export function ErrorText({ children }: { children: ReactNode }) {
  return (
    <T accessibilityRole="alert" style={styles.error}>
      {children}
    </T>
  );
}

export function Loading({ label }: { label?: string }) {
  return (
    <View style={styles.loading}>
      <ActivityIndicator color={colors.primary} />
      {label ? <Muted>{label}</Muted> : null}
    </View>
  );
}

/** A row of choices (segmented control). */
export function Choice<V extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: V; label: string }[];
  value: V;
  onChange: (v: V) => void;
}) {
  return (
    <View style={styles.choices}>
      {options.map((o) => (
        <Pressable
          key={o.value}
          accessibilityRole="radio"
          accessibilityState={{ selected: o.value === value }}
          onPress={() => onChange(o.value)}
          style={[styles.choice, o.value === value && styles.choiceOn]}
        >
          <Text style={[styles.choiceText, o.value === value && { color: colors.white }]}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.paper },
  margin: {
    position: "absolute",
    top: 0,
    bottom: 0,
    width: 1.5,
    backgroundColor: colors.margin,
    opacity: 0.55,
  },
  content: { padding: 20, gap: 14, paddingBottom: 48 },
  text: { color: colors.ink, fontSize: 16, lineHeight: 24, writingDirection: "auto" },
  title: { fontSize: 28, lineHeight: 34, fontWeight: "700", letterSpacing: -0.5 },
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  button: {
    minHeight: 48,
    paddingHorizontal: 18,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: 8,
  },
  primary: { backgroundColor: colors.primary },
  outline: { borderWidth: 1.5, borderColor: colors.primary, backgroundColor: colors.white },
  ghost: { backgroundColor: "transparent" },
  buttonText: { color: colors.white, fontSize: 16, fontWeight: "600" },
  card: {
    backgroundColor: colors.white,
    borderRadius: 8,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 16,
    gap: 8,
  },
  pill: {
    alignSelf: "flex-start",
    fontSize: 12,
    fontWeight: "700",
    paddingHorizontal: 7,
    paddingVertical: 1,
    borderRadius: 4,
    borderWidth: 1.5,
    overflow: "hidden",
  },
  error: { color: colors.danger, fontSize: 14 },
  loading: { padding: 24, alignItems: "center", gap: 10 },
  choices: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  choice: {
    paddingHorizontal: 14,
    paddingVertical: 9,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
  },
  choiceOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  choiceText: { color: colors.ink, fontSize: 14, fontWeight: "500" },
});
