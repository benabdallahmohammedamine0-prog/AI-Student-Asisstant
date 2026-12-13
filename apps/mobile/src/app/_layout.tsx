import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { View } from "react-native";
import { colors } from "@/constants/theme";
import { Loading } from "@/components/ui";
import { SessionProvider, useSession } from "@/lib/session";

export default function RootLayout() {
  return (
    <SessionProvider>
      <StatusBar style="dark" />
      <Navigator />
    </SessionProvider>
  );
}

function Navigator() {
  const { ready, user, t } = useSession();
  if (!ready) {
    return (
      <View style={{ flex: 1, justifyContent: "center", backgroundColor: colors.paper }}>
        <Loading label={t.loading} />
      </View>
    );
  }
  return (
    <Stack
      screenOptions={{
        headerTintColor: colors.violet,
        headerTitleStyle: { color: colors.ink },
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
        <Stack.Screen name="settings" options={{ title: t.settings }} />
      </Stack.Protected>
    </Stack>
  );
}
