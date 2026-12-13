import * as AppleAuthentication from 'expo-apple-authentication';
import { postJson } from '../api/client';
import type { SessionResponse } from '../types/auth';
import { GOOGLE_IOS_CLIENT_ID, GOOGLE_WEB_CLIENT_ID } from './config';
import { clearSession, saveSession } from './session';

type GoogleSignInModule = typeof import('@react-native-google-signin/google-signin');
let google: Promise<GoogleSignInModule> | null = null;

// Google Sign-In is native code that Expo Go does not include: importing it there throws.
// It is loaded on first use, so the rest of the app (and Apple sign-in) still runs in Expo Go.
function loadGoogle(): Promise<GoogleSignInModule> {
  google ??= import('@react-native-google-signin/google-signin').then(
    (module) => {
      module.GoogleSignin.configure({
        // Required for the ID token, which the backend verifies
        webClientId: GOOGLE_WEB_CLIENT_ID,
        iosClientId: GOOGLE_IOS_CLIENT_ID,
      });
      return module;
    },
    () => {
      google = null;
      throw new Error('Google-login kræver et development build og virker ikke i Expo Go.');
    },
  );
  return google;
}

// Each sign-in resolves true when signed in, false when the user cancelled, and throws on errors.
// The provider's ID token is exchanged for the API's own session token.

export async function signInWithGoogle(): Promise<boolean> {
  const { GoogleSignin, isErrorWithCode, isSuccessResponse, statusCodes } = await loadGoogle();
  try {
    await GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
    const response = await GoogleSignin.signIn();
    if (!isSuccessResponse(response)) return false;

    const { idToken } = response.data;
    if (!idToken) throw new Error('Google returnerede ikke et ID-token');

    const session = await postJson<SessionResponse>('/auth/google', { idToken });
    await saveSession(session.token, session.user);
    return true;
  } catch (e) {
    if (isErrorWithCode(e) && e.code === statusCodes.IN_PROGRESS) return false;
    throw e;
  }
}

export async function signInWithApple(): Promise<boolean> {
  try {
    const credential = await AppleAuthentication.signInAsync({
      requestedScopes: [
        AppleAuthentication.AppleAuthenticationScope.FULL_NAME,
        AppleAuthentication.AppleAuthenticationScope.EMAIL,
      ],
    });
    if (!credential.identityToken) throw new Error('Apple returnerede ikke et ID-token');

    // Apple gives the name on the first sign-in only, and not inside the token
    const fullName =
      [credential.fullName?.givenName, credential.fullName?.familyName].filter(Boolean).join(' ') ||
      null;

    const session = await postJson<SessionResponse>('/auth/apple', {
      identityToken: credential.identityToken,
      fullName,
    });
    await saveSession(session.token, session.user);
    return true;
  } catch (e) {
    if (e instanceof Error && 'code' in e && e.code === 'ERR_REQUEST_CANCELED') return false;
    throw e;
  }
}

export async function signOut() {
  // Lets the user pick another Google account next time; harmless after an Apple sign-in
  // Skips Google entirely where its module is unavailable (Expo Go)
  await loadGoogle()
    .then(({ GoogleSignin }) => GoogleSignin.signOut())
    .catch(() => {});
  await clearSession();
}
