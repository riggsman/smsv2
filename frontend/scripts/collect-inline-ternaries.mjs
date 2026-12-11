import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

function walk(directory) {
  const files = [];
  for (const entry of readdirSync(directory)) {
    const path = join(directory, entry);
    if (statSync(path).isDirectory()) files.push(...walk(path));
    else if (entry.endsWith(".tsx")) files.push(path);
  }
  return files;
}

const re = /\b(en|isFrench|lang\s*===\s*"FR"|language\s*===\s*"FR"|user\?\.language\s*===\s*"FR")\s*\?\s*"((?:\\.|[^"\\])*)"\s*:\s*"((?:\\.|[^"\\])*)"/g;
const out = [];

for (const dir of ["app", "components"]) {
  for (const file of walk(join(process.cwd(), dir))) {
    const text = readFileSync(file, "utf8");
    for (const match of text.matchAll(re)) {
      const cond = match[1];
      const first = JSON.parse(`"${match[2]}"`);
      const second = JSON.parse(`"${match[3]}"`);
      const frFirst = cond !== "en";
      const enStr = frFirst ? second : first;
      const frStr = frFirst ? first : second;

      if ((enStr === "EN" && frStr === "FR") || (enStr === "FR" && frStr === "EN")) continue;
      if (/^(en|fr)(-[A-Z]{2})?$/.test(enStr) && /^(en|fr)(-[A-Z]{2})?$/i.test(frStr)) continue;

      out.push({
        file: file.replace(process.cwd() + "\\", ""),
        line: text.slice(0, match.index).split("\n").length,
        en: enStr,
        fr: frStr,
      });
    }
  }
}

const seen = new Set();
const unique = [];
for (const item of out) {
  const key = item.en + "\u0000" + item.fr;
  if (seen.has(key)) continue;
  seen.add(key);
  unique.push({ en: item.en, fr: item.fr, sample: item.file + ":" + item.line });
}

writeFileSync(
  "scripts/inline-ternaries.json",
  JSON.stringify({ total: out.length, unique: unique.length, items: unique, occurrences: out }, null, 2) + "\n",
  "utf8"
);

console.log(JSON.stringify({ total: out.length, unique: unique.length }, null, 2));
