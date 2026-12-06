// @ts-check
import react from "@astrojs/react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "astro/config";

export default defineConfig({
  // The public URL: canonical links and Open Graph tags are built from it. Set the real one.
  site: "https://example.com",
  integrations: [react()],
  vite: { plugins: [tailwindcss()] },
});
