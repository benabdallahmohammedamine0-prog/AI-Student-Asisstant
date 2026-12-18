/**
 * Who is signed in, and in which language the app speaks. The token is read once at
 * start from secure storage; a 401 from the API signs the user out.
 */
import { getLocales } from "expo-localization";
import * as SecureStore from "expo-secure-store";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Platform } from "react-native";
import { STRINGS, type Strings } from "@/i18n/strings";
import { apiGet, apiPatch, apiPost, setToken, setUnauthorizedHandler } from "./api";
import { readToken, writeToken } from "./token-store";
import { type CurrentUser, LANGS, type Lang } from "./types";

const LANG_KEY = "ai_study_ui_language";
// Present while a language picked on this phone has not reached the account yet
// (picked before signing in, or offline).
const UNSENT_KEY = "ai_study_ui_language_unsent";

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

const isLang = (value: string | null): value is Lang =>
  !!value && (LANGS as string[]).includes(value);

async function store(key: string, value: string | null) {
  if (Platform.OS === "web") return; // the web build keeps nothing between visits
  if (value === null) await SecureStore.deleteItemAsync(key);
  else await SecureStore.setItemAsync(key, value);
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(false);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [chosen, setChosen] = useState<Lang | null>(null);
  const unsent = useRef<Lang | null>(null);

  /** Send the picked language to the account; kept for next time if that fails. */
  const sendLanguage = useCallback(async () => {
    const language = unsent.current;
    if (!language) return;
    const r = await apiPatch<CurrentUser>("/auth/me", { ui_language: language });
    if (!r.ok || unsent.current !== language) return; // offline, or changed again meanwhile
    unsent.current = null;
    await store(UNSENT_KEY, null);
  }, []);

  /** The account's language wins, unless one was picked here and not sent yet. */
  const enter = useCallback(
    async (me: CurrentUser) => {
      setUser(me);
      if (unsent.current) {
        await sendLanguage();
      } else {
        setChosen(me.ui_language);
        await store(LANG_KEY, me.ui_language);
      }
    },
    [sendLanguage],
  );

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
        if (isLang(saved)) {
          setChosen(saved);
          if (await SecureStore.getItemAsync(UNSENT_KEY)) unsent.current = saved;
        }
      }
      const token = await readToken();
      if (token) {
        setToken(token);
        const me = await apiGet<CurrentUser>("/auth/me");
        if (me.ok) await enter(me.data);
        else if (me.code !== "network") await forget();
      }
      setReady(true);
    })();
    return () => setUnauthorizedHandler(null);
  }, [forget, enter]);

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
        unsent.current = next;
        void (async () => {
          await store(LANG_KEY, next);
          await store(UNSENT_KEY, "1");
          if (user) await sendLanguage();
        })();
      },
      signedIn: async (token, me) => {
        setToken(token);
        await writeToken(token);
        await enter(me);
      },
      signOut: async () => {
        await apiPost("/auth/logout"); // revokes the session on the server
        await forget();
      },
    };
  }, [ready, user, chosen, forget, enter, sendLanguage]);

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error("useSession outside SessionProvider");
  return session;
}
