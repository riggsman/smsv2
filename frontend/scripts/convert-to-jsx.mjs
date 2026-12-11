import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import ts from "typescript";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

function walk(dir, acc = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (["node_modules", ".next", "dist", ".jsx-out", "lib/router"].includes(entry.name) && entry.isDirectory()) continue;
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === "lib" && dir === root) {
        walk(full, acc);
        continue;
      }
      walk(full, acc);
    } else if (/\.tsx?$/.test(entry.name) && !entry.name.endsWith(".d.ts") && entry.name !== "middleware.ts") {
      if (full.includes(`${path.sep}lib${path.sep}router${path.sep}`)) continue;
      acc.push(full);
    }
  }
  return acc;
}

const compilerOptions = {
  target: ts.ScriptTarget.ES2022,
  module: ts.ModuleKind.ESNext,
  jsx: ts.JsxEmit.ReactJSX,
  isolatedModules: true,
  esModuleInterop: true,
  importsNotUsedAsValues: ts.ImportsNotUsedAsValues.Remove,
};

const files = walk(root);
let count = 0;
for (const source of files) {
  const relative = path.relative(root, source).replace(/\\/g, "/");
  const original = fs.readFileSync(source, "utf8").replace(/^\s*["']use client["'];?\s*/m, "");
  const transpiled = ts.transpileModule(original, {
    compilerOptions,
    fileName: source.endsWith(".tsx") ? "file.tsx" : "file.ts",
    reportDiagnostics: false,
  }).outputText.replace(/^\s*["']use client["'];?\s*/m, "");
  const extension = source.endsWith(".tsx") ? ".jsx" : ".js";
  const target = path.join(root, relative.replace(/\.tsx?$/, extension));
  const text = transpiled.trim() ? transpiled : "export {}\n";
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, text);
  fs.unlinkSync(source);
  count += 1;
}

console.log(`converted ${count}`);
