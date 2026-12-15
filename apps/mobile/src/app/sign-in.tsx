import * as WebBrowser from "expo-web-browser";
import { useState } from "react";
import { StyleSheet, TextInput, View } from "react-native";
import { colors } from "@/constants/theme";
import { Button, Choice, ErrorText, Screen, T, Title } from "@/components/ui";
import { errorText, LANGUAGE_NAMES } from "@/i18n/strings";
import { apiPost } from "@/lib/api";
import { WEB_URL } from "@/lib/config";
import { useSession } from "@/lib/session";
import { LANGS, type Lang, type TokenOut } from "@/lib/types";

/** Email and password only (spec §2: no social sign-in). */
export default function SignInScreen() {
  const { t, lang, setLang, signedIn } = useSession();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    const r =
      mode === "in"
        ? await apiPost<TokenOut>("/auth/token", { email: email.trim(), password })
        : await apiPost<TokenOut>("/auth/token/register", {
            email: email.trim(),
            password,
            display_name: name.trim() || null,
            language: lang,
          });
    setBusy(false);
    if (r.ok) await signedIn(r.data.token, r.data.user);
    else setError(errorText(t, r.status === 429 ? "too_many_requests" : r.code));
  }

  return (
    <Screen>
      <View style={{ height: 40 }} />
      {/* Notebook-page mark: red margin, one highlighted line, ink lines. */}
      <View style={styles.mark} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
        <View style={styles.markMargin} />
        <View style={[styles.markLine, { top: 12, width: 24, backgroundColor: colors.highlight, height: 9 }]} />
        <View style={[styles.markLine, { top: 15.5, width: 20 }]} />
        <View style={[styles.markLine, { top: 28, width: 20 }]} />
        <View style={[styles.markLine, { top: 38, width: 13 }]} />
      </View>
      <Title>{t.appName}</Title>
      <T style={{ fontSize: 18, lineHeight: 28 }}>
        {/* Highlighter stroke behind the promise, as on the web sign-in page. */}
        <T style={{ backgroundColor: colors.highlight, color: colors.ink }}>{t.tagline}</T>
      </T>
      <Choice<Lang>
        options={LANGS.map((l) => ({ value: l, label: LANGUAGE_NAMES[l] }))}
        value={lang}
        onChange={setLang}
      />
      <View style={{ gap: 10, marginTop: 8 }}>
        {mode === "up" && (
          <TextInput
            style={styles.input}
            placeholder={t.displayName}
            value={name}
            onChangeText={setName}
            autoComplete="name"
            accessibilityLabel={t.displayName}
          />
        )}
        <TextInput
          style={styles.input}
          placeholder={t.email}
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
          textContentType="emailAddress"
          accessibilityLabel={t.email}
        />
        <TextInput
          style={styles.input}
          placeholder={mode === "up" ? `${t.password} (${t.passwordHint})` : t.password}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          autoComplete={mode === "up" ? "new-password" : "current-password"}
          textContentType={mode === "up" ? "newPassword" : "password"}
          accessibilityLabel={t.password}
          onSubmitEditing={submit}
        />
        {error && <ErrorText>{error}</ErrorText>}
        <Button
          label={mode === "in" ? t.signIn : t.signUp}
          onPress={submit}
          busy={busy}
          disabled={!email || password.length < (mode === "up" ? 8 : 1)}
        />
        <Button
          variant="ghost"
          label={mode === "in" ? t.toSignUp : t.toSignIn}
          onPress={() => {
            setMode(mode === "in" ? "up" : "in");
            setError(null);
          }}
        />
        {mode === "in" && (
          <Button
            variant="ghost"
            label={t.forgot}
            onPress={() => void WebBrowser.openBrowserAsync(`${WEB_URL}/${lang}/forgot-password`)}
          />
        )}
      </View>
      <View style={{ flexDirection: "row", justifyContent: "center", flexWrap: "wrap" }}>
        <Button
          variant="ghost"
          label={t.privacy}
          onPress={() => void WebBrowser.openBrowserAsync(`${WEB_URL}/${lang}/legal/privacy`)}
        />
        <Button
          variant="ghost"
          label={t.terms}
          onPress={() => void WebBrowser.openBrowserAsync(`${WEB_URL}/${lang}/legal/terms`)}
        />
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({
  input: {
    minHeight: 48,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 8,
    paddingHorizontal: 14,
    fontSize: 16,
    backgroundColor: colors.white,
    color: colors.ink,
  },
  mark: {
    width: 48,
    height: 56,
    borderRadius: 6,
    backgroundColor: colors.white,
    borderWidth: 2,
    borderColor: colors.ink,
    overflow: "hidden",
  },
  markMargin: {
    position: "absolute",
    top: 0,
    bottom: 0,
    left: 10,
    width: 1.5,
    backgroundColor: colors.margin,
  },
  markLine: {
    position: "absolute",
    left: 16,
    height: 2.5,
    borderRadius: 2,
    backgroundColor: colors.primary,
  },
});
