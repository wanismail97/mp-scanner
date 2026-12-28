import { ApiError } from "@mp-scanner/api-client";
import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Logo } from "@/components/Logo";
import { Button, Field, Input, Text } from "@/components/ui";
import { useSession } from "@/hooks/useSession";

export default function LoginScreen() {
  const { signIn, lastServer } = useSession();
  const [server, setServer] = useState(lastServer);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await signIn(server, email, password);
    } catch (err) {
      setError(err instanceof ApiError || err instanceof Error ? err.message : "Unable to sign in");
    } finally {
      setBusy(false);
    }
  }

  return (
    <SafeAreaView style={{ flex: 1 }}>
      <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <ScrollView
          contentContainerStyle={{ flexGrow: 1, justifyContent: "center", padding: 24 }}
          keyboardShouldPersistTaps="handled"
        >
          <View style={{ flexDirection: "row", alignItems: "center", gap: 10, marginBottom: 32 }}>
            <Logo />
            <Text variant="heading" style={{ fontSize: 18 }}>
              MP Scanner
            </Text>
          </View>
          <Text variant="title">Sign in</Text>
          <Text variant="muted" style={{ marginTop: 4, marginBottom: 24 }}>
            Use the account created on your MP Scanner server.
          </Text>
          <View style={{ gap: 16 }}>
            <Field label="Server" hint="Address of your MP Scanner server, e.g. scanner.example.com">
              <Input
                accessibilityLabel="Server"
                value={server}
                onChangeText={setServer}
                autoCapitalize="none"
                autoCorrect={false}
                keyboardType="url"
                placeholder="https://scanner.example.com"
              />
            </Field>
            <Field label="Email">
              <Input
                accessibilityLabel="Email"
                value={email}
                onChangeText={setEmail}
                autoCapitalize="none"
                autoComplete="email"
                keyboardType="email-address"
                textContentType="username"
              />
            </Field>
            <Field label="Password">
              <Input
                accessibilityLabel="Password"
                value={password}
                onChangeText={setPassword}
                secureTextEntry
                autoComplete="password"
                textContentType="password"
                onSubmitEditing={submit}
              />
            </Field>
            {error ? (
              <Text tone="danger" accessibilityRole="alert">
                {error}
              </Text>
            ) : null}
            <Button
              title="Sign in"
              variant="primary"
              loading={busy}
              disabled={!server.trim() || !email.trim() || !password}
              onPress={submit}
            />
          </View>
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
