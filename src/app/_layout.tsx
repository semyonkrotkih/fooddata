import { SplashScreen, Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { Pressable, Text } from 'react-native';
import { loadSession, useSession } from '../auth/session';
import { signOut } from '../auth/signIn';

// Keep the splash screen up until the stored session has been read,
// so a signed-in user never sees the sign-in screen flash by.
SplashScreen.preventAutoHideAsync();
loadSession();

export default function RootLayout() {
  const { isLoading, token } = useSession();
  const signedIn = !!token;

  useEffect(() => {
    if (!isLoading) SplashScreen.hide();
  }, [isLoading]);

  return (
    <>
      <Stack screenOptions={{ headerTintColor: '#2e7d32' }}>
        {/* Reachable only when signed in; signing out moves the user to sign-in */}
        <Stack.Protected guard={signedIn}>
          <Stack.Screen
            name="index"
            options={{
              title: 'Opskrift',
              headerRight: () => (
                <Pressable onPress={signOut} hitSlop={8} accessibilityRole="button">
                  <Text style={{ color: '#2e7d32', fontSize: 16 }}>Log ud</Text>
                </Pressable>
              ),
            }}
          />
          <Stack.Screen name="ingredients" options={{ title: 'Ingredienser' }} />
          <Stack.Screen name="nutrients" options={{ title: 'Næringsstoffer' }} />
        </Stack.Protected>

        <Stack.Protected guard={!signedIn}>
          <Stack.Screen name="sign-in" options={{ headerShown: false }} />
        </Stack.Protected>
      </Stack>
      <StatusBar style="auto" />
    </>
  );
}
