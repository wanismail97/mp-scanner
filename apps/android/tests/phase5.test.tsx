import { fireEvent, render, screen } from "@testing-library/react-native";
import type { ReactNode } from "react";
import { Text } from "react-native";
import { CompareProvider, CompareToggle, useCompare } from "@/features/listings/compare";
import { PriceHistory } from "@/features/listings/PriceChart";
import { ThemeProvider } from "@/hooks/useTheme";

jest.mock("expo-secure-store", () => ({
  getItemAsync: jest.fn(async () => null),
  setItemAsync: jest.fn(async () => undefined),
  deleteItemAsync: jest.fn(async () => undefined),
}));
jest.mock("expo-router", () => ({ usePathname: () => "/", useRouter: () => ({ push: jest.fn() }) }));

const wrap = async (ui: ReactNode) =>
  await render(
    <ThemeProvider>
      <CompareProvider>{ui}</CompareProvider>
    </ThemeProvider>,
  );

const POINTS = [
  { observed_at: "2026-12-01T10:00:00Z", price: "1200.00", currency: "MYR" },
  { observed_at: "2026-12-02T10:00:00Z", price: "1000.00", currency: "MYR" },
];

describe("PriceHistory", () => {
  it("shows the latest price, the change and a readable value per point", async () => {
    await wrap(<PriceHistory points={POINTS} until="2026-12-03T10:00:00Z" />);
    expect(await screen.findByText("Latest")).toBeTruthy();
    expect(screen.getByText(/Down RM\s?200 \(16\.7%\) since first seen/)).toBeTruthy();
    const chart = screen.getByTestId("price-chart");
    await fireEvent(chart, "layout", { nativeEvent: { layout: { width: 320, height: 168 } } });
    await fireEvent(chart, "accessibilityAction", { nativeEvent: { actionName: "decrement" } });
    expect(screen.getByText(/RM\s?1,200/)).toBeTruthy();
    await fireEvent.press(screen.getByText("Show as table"));
    expect(screen.getByText("Hide table")).toBeTruthy();
  });

  it("says when there is no history", async () => {
    await wrap(<PriceHistory points={[]} />);
    expect(await screen.findByText("No price history yet.")).toBeTruthy();
  });
});

function Picked() {
  const { ids } = useCompare();
  return <Text testID="picked">{ids.join(",")}</Text>;
}

describe("CompareToggle", () => {
  it("adds and removes a listing from the comparison", async () => {
    await wrap(
      <>
        <CompareToggle listingId="a" />
        <Picked />
      </>,
    );
    await fireEvent.press(await screen.findByLabelText("Add to comparison"));
    expect(screen.getByTestId("picked").props.children).toBe("a");
    await fireEvent.press(screen.getByLabelText("Remove from comparison"));
    expect(screen.getByTestId("picked").props.children).toBe("");
  });
});
