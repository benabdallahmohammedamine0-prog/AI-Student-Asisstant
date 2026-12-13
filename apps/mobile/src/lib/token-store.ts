/**
 * Where the session token lives: the Keychain (iOS) / Keystore (Android) through
 * expo-secure-store. On Expo web (development preview only) secure storage does not
 * exist, so the token stays in memory and the user signs in again after a reload.
 */
import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

const KEY = "ai_study_session";

export async function readToken(): Promise<string | null> {
  if (Platform.OS === "web") return null;
  return SecureStore.getItemAsync(KEY);
}

export async function writeToken(value: string | null): Promise<void> {
  if (Platform.OS === "web") return;
  if (value) await SecureStore.setItemAsync(KEY, value);
  else await SecureStore.deleteItemAsync(KEY);
}
