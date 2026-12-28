import { createStart } from "@tanstack/react-start";

/**
 * The dashboard renders in the browser: data comes from the API with the session cookie,
 * so server-side rendering adds nothing here and is disabled for all routes.
 */
export const startInstance = createStart(() => ({ defaultSsr: false }));
