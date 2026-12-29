import * as AppleAuthentication from 'expo-apple-authentication';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { signInWithApple, signInWithGoogle, signInWithMicrosoft } from '../auth/signIn';

const errorMessage = (e: unknown) => (e instanceof Error ? e.message : 'Noget gik galt');

// On success the session is saved, and the Stack.Protected guards in _layout.tsx
// switch to the app's screens; this screen does not navigate itself.
export default function SignInScreen() {
  const [appleAvailable, setAppleAvailable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    // Sign in with Apple exists on iOS only
    if (Platform.OS === 'ios') {
      AppleAuthentication.isAvailableAsync().then(setAppleAvailable).catch(() => {});
    }
  }, []);

  async function run(signIn: () => Promise<boolean>) {
    setBusy(true);
    setError(null);
    try {
      await signIn();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <View style={styles.container}>
      <Text style={styles.title}>Log ind</Text>
      <Text style={styles.subtitle}>Log ind for at se og gemme opskrifter.</Text>

      {appleAvailable && (
        <AppleAuthentication.AppleAuthenticationButton
          buttonType={AppleAuthentication.AppleAuthenticationButtonType.SIGN_IN}
          buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.BLACK}
          cornerRadius={8}
          style={styles.button}
          onPress={() => !busy && run(signInWithApple)}
        />
      )}

      <Pressable
        style={({ pressed }) => [styles.button, styles.google, pressed && styles.pressed]}
        onPress={() => run(signInWithGoogle)}
        disabled={busy}
        accessibilityRole="button">
        <Text style={styles.googleText}>Log ind med Google</Text>
      </Pressable>

      <Pressable
        style={({ pressed }) => [styles.button, styles.google, pressed && styles.pressed]}
        onPress={() => run(signInWithMicrosoft)}
        disabled={busy}
        accessibilityRole="button">
        <Text style={styles.googleText}>Log ind med Microsoft</Text>
      </Pressable>

      {busy && <ActivityIndicator style={styles.spinner} color="#2e7d32" />}
      {error && <Text style={styles.error}>{error}</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, justifyContent: 'center', alignItems: 'center', padding: 24, gap: 12 },
  title: { fontSize: 28, fontWeight: '600' },
  subtitle: { fontSize: 16, color: '#555', marginBottom: 16, textAlign: 'center' },
  // The Apple button needs an explicit width and height to render
  button: { width: 280, height: 48 },
  google: {
    borderRadius: 8,
    borderWidth: 1,
    borderColor: '#dadce0',
    backgroundColor: '#fff',
    alignItems: 'center',
    justifyContent: 'center',
  },
  googleText: { fontSize: 17, fontWeight: '500', color: '#1f1f1f' },
  pressed: { opacity: 0.7 },
  spinner: { marginTop: 8 },
  error: { color: '#c62828', textAlign: 'center', marginTop: 8 },
});
