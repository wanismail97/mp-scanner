import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import { renderCss } from "./build-css";

it("tokens.css is up to date with src/index.ts", () => {
  const current = readFileSync(new URL("../src/tokens.css", import.meta.url), "utf8");
  expect(current).toBe(renderCss());
});
