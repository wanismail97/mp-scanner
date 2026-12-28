import { render, screen } from "@testing-library/react-native";
import type { ReactNode } from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { primaryCommand } from "@/features/searches/SearchCommandButton";
import { ThemeProvider } from "@/hooks/useTheme";
import { resolveTheme } from "@/services/theme";

jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
  deleteItemAsync: jest.fn(async () => undefined),
}));

const wrap = async (ui: ReactNode) => await render(<ThemeProvider>{ui}</ThemeProvider>);

describe("resolveTheme", () => {
  it("defaults to dark and follows the system when asked", () => {
    expect(resolveTheme("system", "light")).toBe("light");
    expect(resolveTheme("system", null)).toBe("dark");
    expect(resolveTheme("light", "dark")).toBe("light");
  });
});

describe("primaryCommand", () => {
  it.each([
    ["draft", "start"],
    ["expired", "start"],
    ["active", "pause"],
    ["paused", "resume"],
    ["unknown", null],
  ])("%s -> %s", (status, command) => {
    expect(primaryCommand(status)).toBe(command);
  });
});

describe("StatusBadge", () => {
  it("shows a readable status", async () => {
    await wrap(<StatusBadge status="partial" />);
    expect(await screen.findByText("Partial")).toBeTruthy();
    expect(screen.getByLabelText("Status partial")).toBeTruthy();
  });
});
