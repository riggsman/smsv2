import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const frontendDir = process.cwd();
const dictionaryPath = join(frontendDir, "lib", "i18n", "dictionary.ts");
const collectedPath = join(frontendDir, "scripts", "inline-ternaries.json");

const collected = JSON.parse(readFileSync(collectedPath, "utf8"));
const source = readFileSync(dictionaryPath, "utf8");
const entryPattern = /category:\s*"([^"]+)",\s*en:\s*"((?:\\.|[^"\\])*)",\s*fr:\s*"((?:\\.|[^"\\])*)"/g;
const decode = (raw) => JSON.parse(`"${raw}"`);

const known = new Set();
for (const match of source.matchAll(entryPattern)) {
  known.add(`${decode(match[2])}\u0000${decode(match[3])}`);
}

const additions = [];
const seen = new Set();
for (const item of collected.items) {
  const key = `${item.en}\u0000${item.fr}`;
  if (known.has(key) || seen.has(key)) continue;
  seen.add(key);
  additions.push(item);
}

if (!additions.length) {
  console.log("No missing translation pairs found.");
  process.exit(0);
}

const closing = source.lastIndexOf("];");
if (closing === -1) throw new Error("dictionary closing not found");
const block = additions
  .map(({ en, fr }) => `  { category: "common", en: ${JSON.stringify(en)}, fr: ${JSON.stringify(fr)} },`)
  .join("\n");
writeFileSync(dictionaryPath, `${source.slice(0, closing)}${block}\n${source.slice(closing)}`, "utf8");
console.log(`Added ${additions.length} missing translation pairs.`);
