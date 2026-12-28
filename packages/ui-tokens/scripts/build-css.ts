/** Generate src/tokens.css from src/index.ts: `npm run build:css -w @mp-scanner/ui-tokens`. */
import { writeFileSync } from "node:fs";
import { colors, motion, radius } from "../src/index.ts";

export function renderCss(): string {
  const kebab = (k: string) => k.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`);
  const vars = (set: Record<string, string>) =>
    Object.entries(set).map(([k, v]) => `  --mps-${kebab(k)}: ${v};`);
  return [
    "/* Generated from src/index.ts by scripts/build-css.ts — do not edit by hand. */",
    '/* Light theme: set data-theme="light" on <html>. */',
    ":root {",
    ...vars(colors.dark),
    ...Object.entries(radius).map(([k, v]) => `  --mps-radius-${k}: ${v}px;`),
    `  --mps-motion-fast: ${motion.fast};`,
    `  --mps-motion-base: ${motion.base};`,
    `  --mps-easing: ${motion.easing};`,
    "  color-scheme: dark;",
    "}",
    "",
    ':root[data-theme="light"] {',
    ...vars(colors.light),
    "  color-scheme: light;",
    "}",
    "",
  ].join("\n");
}

if (process.argv[1]?.endsWith("build-css.ts")) {
  writeFileSync(new URL("../src/tokens.css", import.meta.url), renderCss());
  console.log("Wrote src/tokens.css");
}
