import { ApiError } from "@mp-scanner/api-client";
import { QueryClient, QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { SessionProvider, useSession } from "@/hooks/useSession";
import { ThemeProvider, useTheme } from "@/hooks/useTheme";
import { configureForegroundHandling } from "@/services/notificationsSetup";

configureForegroundHandling();

function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 10_000,
        retry: (count, err) => !(err instanceof ApiError && err.status < 500) && count < 2,
      },
    },
  });
}

function RootStack() {
  const { ready, session } = useSession();
  const { c, theme } = useTheme();
  const qc = useQueryClient();
  const signedIn = !!session;

  // Never show one account's cached data to the next.
  useEffect(() => {
    if (!signedIn) qc.clear();
  }, [signedIn, qc]);

  if (!ready) return null;
  return (
    <>
      <StatusBar style={theme === "dark" ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerShown: false,
          contentStyle: { backgroundColor: c.background },
          animation: "fade",
        }}
      >
        <Stack.Protected guard={!signedIn}>
          <Stack.Screen name="login" />
        </Stack.Protected>
        <Stack.Protected guard={signedIn}>
          <Stack.Screen name="(app)" />
        </Stack.Protected>
      </Stack>
    </>
  );
}

export default function RootLayout() {
  const [queryClient] = useState(makeQueryClient);
  return (
    <SafeAreaProvider>
      <ThemeProvider>
        <SessionProvider>
          <QueryClientProvider client={queryClient}>
            <RootStack />
          </QueryClientProvider>
        </SessionProvider>
      </ThemeProvider>
    </SafeAreaProvider>
  );
}
