/**
 * Who is signed in, and in which language the app speaks. The token is read once at
 * start from secure storage; a 401 from the API signs the user out.
 */
import { getLocales } from "expo-localization";
import * as SecureStore from "expo-secure-store";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Platform } from "react-native";
import { STRINGS, type Strings } from "@/i18n/strings";
import { apiGet, apiPost, setToken, setUnauthorizedHandler } from "./api";
import { readToken, writeToken } from "./token-store";
import { type CurrentUser, LANGS, type Lang } from "./types";

const LANG_KEY = "ai_study_ui_language";

type Session = {
  ready: boolean;
  user: CurrentUser | null;
  lang: Lang;
  rtl: boolean;
  t: Strings;
  setLang: (lang: Lang) => void;
  signedIn: (token: string, user: CurrentUser) => Promise<void>;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<Session | null>(null);

function deviceLanguage(): Lang {
  const code = getLocales()[0]?.languageCode ?? "fr";
  return (LANGS as string[]).includes(code) ? (code as Lang) : "fr";
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [chosen, setChosen] = useState<Lang | null>(null);

  const forget = useCallback(async () => {
    setToken(null);
    setUser(null);
    await writeToken(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => void forget());
    (async () => {
      if (Platform.OS !== "web") {
        const saved = await SecureStore.getItemAsync(LANG_KEY);
        if (saved && (LANGS as string[]).includes(saved)) setChosen(saved as Lang);
      }
      const token = await readToken();
      if (token) {
        setToken(token);
        const me = await apiGet<CurrentUser>("/auth/me");
        if (me.ok) setUser(me.data);
        else if (me.code !== "network") await forget();
      }
      setReady(true);
    })();
    return () => setUnauthorizedHandler(null);
  }, [forget]);

  const value = useMemo<Session>(() => {
    const lang = chosen ?? user?.ui_language ?? deviceLanguage();
    return {
      ready,
      user,
      lang,
      rtl: lang === "ar",
      t: STRINGS[lang],
      setLang: (next) => {
        setChosen(next);
        if (Platform.OS !== "web") void SecureStore.setItemAsync(LANG_KEY, next);
      },
      signedIn: async (token, me) => {
        setToken(token);
        await writeToken(token);
        setUser(me);
      },
      signOut: async () => {
        await apiPost("/auth/logout"); // revokes the session on the server
        await forget();
      },
    };
  }, [ready, user, chosen, forget]);

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession outside SessionProvider");
  return session;
}
