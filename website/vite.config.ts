import { defineConfig, type Plugin } from "vite";
import { readFileSync } from "node:fs";

// Claim sentences are written into the HTML at build time from claims.json, so the page text and the
// claims file cannot drift apart; build/check_projection.py compares them again after the build.
function claimSentences(): Plugin {
  const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return {
    name: "claim-sentences",
    transformIndexHtml(html) {
      const claims = JSON.parse(readFileSync(new URL("../claims.json", import.meta.url), "utf8")).claims as { id: string; text: string }[];
      const byId = new Map(claims.map((c) => [c.id, c.text]));
      return html.replace(/<span data-claim="(C\d+)"><\/span>/g, (_m, id: string) => {
        const text = byId.get(id);
        if (!text) throw new Error(`claim ${id} is not in claims.json`);
        return `<span data-claim="${id}">${escape(text)}</span>`;
      });
    },
  };
}

// SITE_BASE is the path the host serves the site under; Codex sets it at deploy time.
export default defineConfig({
  base: process.env.SITE_BASE ?? "./",
  plugins: [claimSentences()],
  build: { outDir: "dist", emptyOutDir: true, assetsInlineLimit: 0, rollupOptions: { input: { main: "index.html", notfound: "404.html" } } },
});
