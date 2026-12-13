// OAuth client IDs from Google Cloud Console (APIs & Services > Credentials). They are not
// secrets: they ship inside the app. Override them with EXPO_PUBLIC_* variables if needed.
//
// Web client ID: the client of type "Web application". Google issues the ID token for this
// audience, so the backend's GOOGLE_CLIENT_IDS setting must list the same value.
export const GOOGLE_WEB_CLIENT_ID =
  process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '858856995456-u9coaa21mm5kf5q7rd4607s693beg4fs.apps.googleusercontent.com';

// iOS client ID: the client of type "iOS" for bundle ID com.skrotkih.helloworld. Its reversed
// form (com.googleusercontent.apps.<id>) is the iosUrlScheme in app.json.
// Android needs no ID here: Google matches the app by package name and signing certificate
// SHA-1, registered on a client of type "Android".
export const GOOGLE_IOS_CLIENT_ID =
  process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ?? '858856995456-u9coaa21mm5kf5q7rd4607s693beg4fs.apps.googleusercontent.com';
