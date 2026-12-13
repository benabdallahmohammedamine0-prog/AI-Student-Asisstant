import { Button, Card, Choice, Muted, Screen, T } from "@/components/ui";
import { fill, LANGUAGE_NAMES } from "@/i18n/strings";
import { useSession } from "@/lib/session";
import { LANGS, type Lang } from "@/lib/types";

export default function SettingsScreen() {
  const { t, lang, setLang, user, signOut } = useSession();
  return (
    <Screen>
      <Card style={{ gap: 12 }}>
        <T style={{ fontWeight: "600" }}>{t.language}</T>
        <Choice<Lang>
          options={LANGS.map((l) => ({ value: l, label: LANGUAGE_NAMES[l] }))}
          value={lang}
          onChange={setLang}
        />
      </Card>
      {user && <Muted>{fill(t.signedInAs, { email: user.email })}</Muted>}
      <Button variant="outline" label={t.logout} onPress={() => void signOut()} />
    </Screen>
  );
}
