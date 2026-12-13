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
import { colors } from "@/constants/theme";
import { useSession } from "@/lib/session";

/** A scrolling page whose layout follows the app language (RTL for Arabic). */
export function Screen({ children, scroll = true }: { children: ReactNode; scroll?: boolean }) {
  const { rtl } = useSession();
  const direction: ViewStyle = { direction: rtl ? "rtl" : "ltr" };
  return (
    <SafeAreaView edges={["bottom", "left", "right"]} style={[styles.safe, direction]}>
      {scroll ? (
        <ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled">
          {children}
        </ScrollView>
      ) : (
        <View style={[styles.content, { flex: 1 }]}>{children}</View>
      )}
    </SafeAreaView>
  );
}

/** Text whose direction follows its own content (Arabic summary in a French app…). */
export function T({ style, ...props }: TextProps) {
  return <Text {...props} style={[styles.text, style]} />;
}

export function Title({ children }: { children: ReactNode }) {
  return (
    <T accessibilityRole="header" style={styles.title}>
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
      {busy && <ActivityIndicator color={variant === "primary" ? colors.white : colors.violet} />}
      <Text style={[styles.buttonText, variant !== "primary" && { color: colors.violet }]}>{label}</Text>
    </Pressable>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: ViewStyle | ViewStyle[] }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Pill({ label, tone }: { label: string; tone: "course" | "ai" | "neutral" }) {
  const palette =
    tone === "course"
      ? { color: colors.course, backgroundColor: colors.courseBg }
      : tone === "ai"
        ? { color: colors.ai, backgroundColor: colors.aiBg }
        : { color: colors.muted, backgroundColor: colors.border };
  return <Text style={[styles.pill, palette]}>{label}</Text>;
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
      <ActivityIndicator color={colors.violet} />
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
  content: { padding: 20, gap: 14, paddingBottom: 48 },
  text: { color: colors.ink, fontSize: 16, lineHeight: 24, writingDirection: "auto" },
  title: { fontSize: 26, lineHeight: 32, fontWeight: "600", letterSpacing: -0.3 },
  muted: { color: colors.muted, fontSize: 14, lineHeight: 20 },
  button: {
    minHeight: 48,
    paddingHorizontal: 18,
    borderRadius: 12,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: 8,
  },
  primary: { backgroundColor: colors.violet },
  outline: { borderWidth: 1, borderColor: colors.violet, backgroundColor: colors.white },
  ghost: { backgroundColor: "transparent" },
  buttonText: { color: colors.white, fontSize: 16, fontWeight: "600" },
  card: {
    backgroundColor: colors.white,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: colors.border,
    padding: 16,
    gap: 8,
  },
  pill: {
    alignSelf: "flex-start",
    fontSize: 12,
    fontWeight: "700",
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 6,
    overflow: "hidden",
  },
  error: { color: colors.danger, fontSize: 14 },
  loading: { padding: 24, alignItems: "center", gap: 10 },
  choices: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  choice: {
    paddingHorizontal: 14,
    paddingVertical: 9,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.white,
  },
  choiceOn: { backgroundColor: colors.violet, borderColor: colors.violet },
  choiceText: { color: colors.ink, fontSize: 14, fontWeight: "500" },
});
