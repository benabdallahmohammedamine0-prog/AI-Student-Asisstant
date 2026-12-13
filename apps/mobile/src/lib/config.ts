/**
 * Public settings of the app. `EXPO_PUBLIC_*` variables are bundled into the app, so
 * they must never hold a secret: the API URL is public, keys stay on the server.
 *
 * Defaults: an iOS simulator or Expo web reach the computer at localhost; an Android
 * emulator reaches it at 10.0.2.2. On a real phone, set EXPO_PUBLIC_API_URL to the
 * computer's LAN address (e.g. http://192.168.1.20:8000/api/v1) in apps/mobile/.env.
 */
import { Platform } from "react-native";

const fallback =
  Platform.OS === "android" ? "http://10.0.2.2:8000/api/v1" : "http://localhost:8000/api/v1";

export const API_URL = (process.env.EXPO_PUBLIC_API_URL || fallback).replace(/\/$/, "");

/** The web app, for pages the mobile app does not have yet (password reset, PDF viewer). */
export const WEB_URL = (process.env.EXPO_PUBLIC_WEB_URL || "http://localhost:3000").replace(/\/$/, "");

export const POLL_MS = 2500; // spec §5: clients poll every 2–3 seconds
