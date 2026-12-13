import * as SecureStore from 'expo-secure-store';
import { useSyncExternalStore } from 'react';
import type { User } from '../types/auth';

// The signed-in user and the API session token, kept in SecureStore across app restarts.
// Same external-store pattern as store/recipeStore.ts.
type State = {
  // True until the stored session has been read at startup
  isLoading: boolean;
  token: string | null;
  user: User | null;
};

const TOKEN_KEY = 'session.token';
const USER_KEY = 'session.user';

let state: State = { isLoading: true, token: null, user: null };
const listeners = new Set<() => void>();

function update(next: Partial<State>) {
  state = { ...state, ...next };
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function getSession() {
  return state;
}

export function useSession() {
  return useSyncExternalStore(subscribe, getSession, getSession);
}

export function getToken() {
  return state.token;
}

// Reads the stored session; called once at startup. A stored token that has expired is
// cleared by the first API call answering 401.
export async function loadSession() {
  try {
    const [token, user] = await Promise.all([
      SecureStore.getItemAsync(TOKEN_KEY),
      SecureStore.getItemAsync(USER_KEY),
    ]);
    update({ isLoading: false, token, user: token && user ? (JSON.parse(user) as User) : null });
  } catch {
    update({ isLoading: false, token: null, user: null });
  }
}

export async function saveSession(token: string, user: User) {
  await Promise.all([
    SecureStore.setItemAsync(TOKEN_KEY, token),
    SecureStore.setItemAsync(USER_KEY, JSON.stringify(user)),
  ]);
  update({ token, user });
}

// Signing out (or the API rejecting the token) sends the app back to the sign-in screen,
// through the Stack.Protected guards in app/_layout.tsx.
export async function clearSession() {
  update({ token: null, user: null });
  await Promise.all([
    SecureStore.deleteItemAsync(TOKEN_KEY),
    SecureStore.deleteItemAsync(USER_KEY),
  ]).catch(() => {});
}
