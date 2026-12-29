import * as AppleAuthentication from 'expo-apple-authentication';
import {
  AuthRequest,
  exchangeCodeAsync,
  fetchDiscoveryAsync,
  makeRedirectUri,
} from 'expo-auth-session';
import * as WebBrowser from 'expo-web-browser';
import { TurboModuleRegistry } from 'react-native';
import { postJson } from '../api/client';
import type { SessionResponse } from '../types/auth';
import {
  ENTRA_CLIENT_ID,
  ENTRA_TENANT_ID,
  GOOGLE_IOS_CLIENT_ID,
  GOOGLE_WEB_CLIENT_ID,
} from './config';
import { clearSession, saveSession } from './session';

// Closes the sign-in browser when it redirects back to the app
WebBrowser.maybeCompleteAuthSession();

type GoogleSignInModule = typeof import('@react-native-google-signin/google-signin');
let google: Promise<GoogleSignInModule> | null = null;

// Google Sign-In is native code that Expo Go does not include: importing it there throws.
// It is loaded on first use, so the rest of the app (and Apple sign-in) still runs in Expo Go.
function loadGoogle(): Promise<GoogleSignInModule> {
  // Check for the native module first: importing without it throws an Invariant Violation
  // (Expo Go, or a dev build made before the plugin was added)
  if (!TurboModuleRegistry.get('RNGoogleSignin')) {
    return Promise.reject(
      new Error('Google-login kræver et development build og virker ikke i Expo Go.'),
    );
  }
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

// Microsoft (Entra ID) goes through fooddata-api's built-in authentication (Easy Auth):
// 1. Sign in with Entra in the browser (authorization code + PKCE, no client secret).
// 2. Post the tokens to /.auth/login/aad; Easy Auth validates them and returns its session token.
// 3. Call /auth/microsoft with that token in X-ZUMO-AUTH; the API returns its own session token.
export async function signInWithMicrosoft(): Promise<boolean> {
  const discovery = await fetchDiscoveryAsync(
    `https://login.microsoftonline.com/${ENTRA_TENANT_ID}/v2.0`,
  );
  // nutrio://auth in a development build. Expo Go gives exp://<dev machine IP>:8081/--/auth,
  // which works only if that exact URI is also registered on the app registration.
  const redirectUri = makeRedirectUri({ scheme: 'nutrio', path: 'auth' });
  const request = new AuthRequest({
    clientId: ENTRA_CLIENT_ID,
    redirectUri,
    // The API's own scope makes the access token's audience fooddata-api, which Easy Auth accepts
    scopes: ['openid', 'profile', 'email', `api://${ENTRA_CLIENT_ID}/user_impersonation`],
  });
  const result = await request.promptAsync(discovery);
  if (result.type === 'cancel' || result.type === 'dismiss') return false;
  if (result.type !== 'success') {
    const reason = result.type === 'error' ? result.error?.message : result.type;
    throw new Error(`Microsoft-login mislykkedes: ${reason ?? 'ukendt fejl'}`);
  }

  const tokens = await exchangeCodeAsync(
    {
      clientId: ENTRA_CLIENT_ID,
      code: result.params.code,
      redirectUri,
      extraParams: { code_verifier: request.codeVerifier ?? '' },
    },
    discovery,
  );

  // Errors name the failing step: the Azure sign-in layer or the API itself
  const step = <T,>(name: string, call: Promise<T>) =>
    call.catch((e: unknown) => {
      throw new Error(`${name}: ${e instanceof Error ? e.message : String(e)}`);
    });
  const easyAuth = await step(
    '/.auth/login/aad',
    postJson<{ authenticationToken: string }>('/.auth/login/aad', {
      access_token: tokens.accessToken,
      id_token: tokens.idToken,
    }),
  );
  const session = await step(
    '/auth/microsoft',
    postJson<SessionResponse>('/auth/microsoft', {}, { 'X-ZUMO-AUTH': easyAuth.authenticationToken }),
  );
  await saveSession(session.token, session.user);
  return true;
}

export async function signOut() {
  // Lets the user pick another Google account next time; harmless after an Apple sign-in
  // Skips Google entirely where its module is unavailable (Expo Go)
  await loadGoogle()
    .then(({ GoogleSignin }) => GoogleSignin.signOut())
    .catch(() => {});
  await clearSession();
}
