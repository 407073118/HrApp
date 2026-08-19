import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import 'react-native-reanimated';

import { palette } from '@/src/theme/tokens';

export default function RootLayout() {
  return (
    <>
      <Stack
        screenOptions={{
          animation: 'fade_from_bottom',
          contentStyle: { backgroundColor: palette.ink },
          headerShown: false,
        }}>
        <Stack.Screen name="(tabs)" />
        <Stack.Screen name="brief/[id]" />
        <Stack.Screen name="report/[id]" />
        <Stack.Screen name="privacy" />
      </Stack>
      <StatusBar style="dark" />
    </>
  );
}
