import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const frontendDir = process.cwd();
const dictionaryPath = join(frontendDir, "lib", "i18n", "dictionary.ts");
const messagesDir = join(frontendDir, "messages");

const source = readFileSync(dictionaryPath, "utf8");
const entryPattern = /category:\s*"([^"]+)",\s*en:\s*"((?:\\.|[^"\\])*)",\s*fr:\s*"((?:\\.|[^"\\])*)"/g;

const slugify = (value) =>
  value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim()
    .split(" ")
    .filter(Boolean)
    .slice(0, 10)
    .join("-") || "text";

const usedKeys = new Map();
const enMessages = {};
const frMessages = {};
const byEn = {};
const byFr = {};
const entries = [];

for (const match of source.matchAll(entryPattern)) {
  const category = match[1];
  const en = JSON.parse(`"${match[2]}"`);
  const fr = JSON.parse(`"${match[3]}"`);
  const baseKey = `${category}.${slugify(en)}`;
  const count = usedKeys.get(baseKey) ?? 0;
  usedKeys.set(baseKey, count + 1);
  const key = count === 0 ? baseKey : `${baseKey}-${count + 1}`;

  enMessages[key] = en;
  frMessages[key] = fr;
  byEn[en] = key;
  byFr[fr] = key;
  entries.push({ key, category, en, fr });
}

mkdirSync(messagesDir, { recursive: true });
writeFileSync(join(messagesDir, "en.json"), `${JSON.stringify(enMessages, null, 2)}\n`, "utf8");
writeFileSync(join(messagesDir, "fr.json"), `${JSON.stringify(frMessages, null, 2)}\n`, "utf8");
writeFileSync(
  join(frontendDir, "lib", "i18n", "key-map.json"),
  `${JSON.stringify({ byEn, byFr, entries }, null, 2)}\n`,
  "utf8"
);

console.log(`Generated ${entries.length} translation keys.`);
