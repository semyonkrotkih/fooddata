// OAuth client IDs from Google Cloud Console (APIs & Services > Credentials). They are not
// secrets: they ship inside the app. Override them with EXPO_PUBLIC_* variables if needed.
//
// Web client ID: the client of type "Web application". Google issues the ID token for this
// audience, so the backend's GOOGLE_CLIENT_IDS setting must list the same value.
export const GOOGLE_WEB_CLIENT_ID =
  process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '534497458061-4f9m05fbbfap7ja28hiufj6k5g5h7o3a.apps.googleusercontent.com';

// iOS client ID: the client of type "iOS" for bundle ID dk.coded.nutrio. Its reversed
// form (com.googleusercontent.apps.<id>) is the iosUrlScheme in app.json.
// Android needs no ID here: Google matches the app by package name and signing certificate
// SHA-1, registered on a client of type "Android".
export const GOOGLE_IOS_CLIENT_ID =
  process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ?? '534497458061-nloht72heu7tgkqe9npp477v1uhn6red.apps.googleusercontent.com';

// Microsoft Entra ID: the app registration behind the fooddata-api container app's built-in
// authentication. The app signs in as a public client with PKCE, so it needs no client secret;
// the secret (microsoft-provider-authentication-secret) stays with the container app.
// The registration needs a "Mobile and desktop applications" redirect URI of nutrio://auth.
export const ENTRA_CLIENT_ID =
  process.env.EXPO_PUBLIC_ENTRA_CLIENT_ID ?? '047a4634-535e-41b8-9e19-0758baea4a25';
export const ENTRA_TENANT_ID =
  process.env.EXPO_PUBLIC_ENTRA_TENANT_ID ?? '10d205c2-2d4f-4105-9d31-7c83c352f32e';
