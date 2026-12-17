import {
  BricolageGrotesque_600SemiBold,
  BricolageGrotesque_700Bold,
  useFonts,
} from "@expo-google-fonts/bricolage-grotesque";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { View } from "react-native";
import { colors, fonts } from "@/constants/theme";
import { Loading } from "@/components/ui";
import { SessionProvider, useSession } from "@/lib/session";

export default function RootLayout() {
  return (
    // Gestures (pinch to zoom in the PDF viewer) need this root.
    <GestureHandlerRootView style={{ flex: 1 }}>
      <SessionProvider>
        <StatusBar style="dark" />
        <Navigator />
      </SessionProvider>
    </GestureHandlerRootView>
  );
}

function Navigator() {
  const { ready, user, t, rtl } = useSession();
  // Heading font files ship inside the app bundle; nothing is fetched at run time.
  const [fontsLoaded, fontError] = useFonts({ BricolageGrotesque_600SemiBold, BricolageGrotesque_700Bold });
  if (!ready || (!fontsLoaded && !fontError)) {
    return (
      <View style={{ flex: 1, justifyContent: "center", backgroundColor: colors.paper }}>
        <Loading label={t.loading} />
      </View>
    );
  }
  return (
    <Stack
      screenOptions={{
        headerTintColor: colors.primary,
        // Latin titles in the notebook face; Arabic keeps the system font.
        headerTitleStyle: { color: colors.ink, fontFamily: rtl ? undefined : fonts.headingMedium },
        headerStyle: { backgroundColor: colors.paper },
        headerShadowVisible: false,
        contentStyle: { backgroundColor: colors.paper },
      }}
    >
      {/* Signed out: only the sign-in screen. Signed in: everything else. */}
      <Stack.Protected guard={!user} redirectTo="index">
        <Stack.Screen name="sign-in" options={{ headerShown: false }} />
      </Stack.Protected>
      <Stack.Protected guard={!!user} redirectTo="sign-in">
        <Stack.Screen name="index" options={{ title: t.courses }} />
        <Stack.Screen name="course/[id]" options={{ title: "" }} />
        <Stack.Screen name="document/[id]" options={{ title: "" }} />
        <Stack.Screen name="summary/[id]" options={{ title: "" }} />
        <Stack.Screen name="revise/[id]" options={{ title: t.revise }} />
        <Stack.Screen name="today" options={{ title: t.todayTitle }} />
        <Stack.Screen name="tutor/[id]" options={{ title: t.tutor }} />
        <Stack.Screen name="pdf/[id]" options={{ title: t.pdf }} />
        <Stack.Screen name="settings" options={{ title: t.settings }} />
      </Stack.Protected>
    </Stack>
  );
}
