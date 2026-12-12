import { StyleSheet, Text, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { colors } from "@/constants/theme";

/**
 * Phase 1 skeleton screen. The mobile app comes after the web MVP (spec §14);
 * this screen only proves the Expo Router setup and brand tokens work.
 */
export default function HomeScreen() {
  return (
    <SafeAreaView style={styles.safe}>
      <View style={styles.container}>
        <View style={styles.mark} accessibilityElementsHidden>
          <View style={styles.fold} />
        </View>
        <Text style={styles.title} accessibilityRole="header">
          AI Study Assistant
        </Text>
        <Text style={styles.body}>
          Transforme tes cours PDF en résumés clairs, schémas et cartes mentales, avec chaque
          idée reliée à sa page.
        </Text>
        <Text style={styles.note}>
          L&apos;application mobile arrive après la version web. Cet écran vérifie seulement la
          configuration.
        </Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.paper },
  container: { flex: 1, justifyContent: "center", padding: 28, gap: 14 },
  mark: {
    width: 48,
    height: 58,
    borderRadius: 8,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
    overflow: "hidden",
  },
  fold: {
    position: "absolute",
    top: 0,
    right: 0,
    width: 18,
    height: 18,
    borderBottomLeftRadius: 4,
    backgroundColor: colors.violet,
  },
  title: { fontSize: 30, fontWeight: "600", color: colors.ink, letterSpacing: -0.5 },
  body: { fontSize: 16, lineHeight: 24, color: colors.ink, maxWidth: 520 },
  note: { fontSize: 14, lineHeight: 20, color: colors.muted, maxWidth: 520 },
});
