import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { createLogger } from "vite";

const logger = createLogger();
const logError = logger.error;
logger.error = (message, options) => {
  // Vite includes the incoming URL in transport errors.
  logError(
    message.replace(/http proxy error:[^\r\n]*/, "http proxy error: /api"),
    options,
  );
};

// Fixed local upstream: no browser-supplied target and no backend CORS changes.
const proxy = {
  "/api": { target: "http://127.0.0.1:8000", followRedirects: false },
};

export default defineConfig({
  customLogger: logger,
  plugins: [react(), tailwindcss()],
  server: { proxy, strictPort: true },
  preview: { proxy, strictPort: true },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
  },
});
