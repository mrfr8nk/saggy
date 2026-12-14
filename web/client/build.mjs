// Bundles src/main.tsx -> ../static/dist/{app.js,app.css}. Usage: node build.mjs [--watch]
import { build, context } from "esbuild";
import { cpSync, mkdirSync, rmSync } from "node:fs";

const out = "../static/dist";
rmSync(out, { recursive: true, force: true });
mkdirSync(out, { recursive: true });
cpSync("public", "../static/img", { recursive: true });

const opts = {
  entryPoints: { app: "src/main.tsx" }, outdir: out, bundle: true, minify: true, sourcemap: false, target: "es2020", format: "iife",
  jsx: "automatic", loader: { ".woff2": "file", ".woff": "file", ".ttf": "file" }, assetNames: "fonts/[name]-[hash]", legalComments: "none",
  nodePaths: process.env.NODE_PATH ? process.env.NODE_PATH.split(":") : [], logLevel: "info",
  define: { "process.env.NODE_ENV": '"production"' },
};
if (process.argv.includes("--watch")) { const c = await context(opts); await c.watch(); console.log("watching…"); } else await build(opts);
