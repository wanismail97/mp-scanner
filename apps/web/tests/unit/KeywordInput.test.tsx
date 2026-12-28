import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { KeywordInput } from "~/features/searches/KeywordInput";

function Harness({ initial = [] as string[] }) {
  const [value, setValue] = useState(initial);
  return (
    <>
      <KeywordInput id="kw" value={value} onChange={setValue} />
      <output data-testid="value">{value.join("|")}</output>
    </>
  );
}

describe("KeywordInput", () => {
  it("adds on Enter and comma, ignores duplicates, removes with Backspace", () => {
    render(<Harness />);
    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "iPhone 15" } });
    fireEvent.keyDown(input, { key: "Enter" });
    fireEvent.change(input, { target: { value: "iphone 15, 256GB" } });
    fireEvent.blur(input);
    expect(screen.getByTestId("value").textContent).toBe("iPhone 15|256GB");
    fireEvent.keyDown(input, { key: "Backspace" });
    expect(screen.getByTestId("value").textContent).toBe("iPhone 15");
  });

  it("removes a keyword with its button", () => {
    render(<Harness initial={["a", "b"]} />);
    fireEvent.click(screen.getByRole("button", { name: "Remove a" }));
    expect(screen.getByTestId("value").textContent).toBe("b");
  });
});
