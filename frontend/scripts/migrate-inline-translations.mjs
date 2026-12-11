import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const frontendDir = process.cwd();
const keyMap = JSON.parse(readFileSync(join(frontendDir, "lib", "i18n", "key-map.json"), "utf8"));
const stringPattern = String.raw`"((?:\\.|[^"\\])*)"`;
const conditionSource = String.raw`en|isFrench|lang\s*===\s*"FR"|language\s*===\s*"FR"|user\?\.language\s*===\s*"FR"`;
const pairCallPattern = new RegExp(String.raw`\bt\(\s*${stringPattern}\s*,\s*${stringPattern}\s*\)`, "g");
const conditionalPattern = new RegExp(String.raw`\b(${conditionSource})\s*\?\s*${stringPattern}\s*:\s*${stringPattern}`, "g");
const syntaxDamagePattern = /\ben tx\(|\bisFrench\s+tx\(|\b(?:lang|language|en|isFrench|user\??\.language)\s*===\s*"(?:FR|EN)"\s+tx\(/g;
const localHelperPattern = /^\s*const t = \((?:en|fr|lang), (?:en|fr|lang)\)/;

const decode = (raw) => JSON.parse(`"${raw}"`);
const isLocaleToggle = (first, second) =>
  (first === "EN" && second === "FR") || (first === "FR" && second === "EN") || (/^(?:en|fr)(?:-[A-Z]{2})?$/i.test(first) && /^(?:en|fr)(?:-[A-Z]{2})?$/i.test(second));

function findKey(first, second) {
  const exact = keyMap.entries?.find((entry) => (entry.en === first && entry.fr === second) || (entry.en === second && entry.fr === first));
  if (exact) return exact.key;
  if (keyMap.byEn[first] && keyMap.byFr[second]) return keyMap.byEn[first];
  if (keyMap.byEn[second] && keyMap.byFr[first]) return keyMap.byEn[second];
  if (keyMap.byEn[first] && first === second) return keyMap.byEn[first];
  return null;
}

function walk(directory) {
  const files = [];
  for (const entry of readdirSync(directory)) {
    const path = join(directory, entry);
    if (statSync(path).isDirectory()) {
      files.push(...walk(path));
    } else if (entry.endsWith(".tsx")) {
      files.push(path);
    }
  }
  return files;
}

const unresolved = [];
const changed = [];

for (const directory of [join(frontendDir, "app"), join(frontendDir, "components")]) {
  for (const file of walk(directory)) {
    let source = readFileSync(file, "utf8");
    const original = source;
    let missing = 0;

    source = source.replace(syntaxDamagePattern, "tx(");

    source = source.replace(pairCallPattern, (whole, firstRaw, secondRaw) => {
      const first = decode(firstRaw);
      const second = decode(secondRaw);
      if (isLocaleToggle(first, second)) return whole;
      const key = findKey(first, second);
      if (!key) {
        missing += 1;
        return whole;
      }
      return `tx(${JSON.stringify(key)})`;
    });

    source = source.replace(conditionalPattern, (whole, condition, firstRaw, secondRaw) => {
      const first = decode(firstRaw);
      const second = decode(secondRaw);
      if (isLocaleToggle(first, second)) return whole;
      const key = findKey(first, second);
      if (!key) {
        missing += 1;
        return whole;
      }
      return `tx(${JSON.stringify(key)})`;
    });

    source = source
      .split("\n")
      .filter((line) => !localHelperPattern.test(line))
      .join("\n");

    if (source !== original) {
      if (!source.includes('from "@/lib/i18n/translate"')) {
        if (source.startsWith('"use client";')) {
          source = source.replace('"use client";', '"use client";\n\nimport { tx } from "@/lib/i18n/translate";');
        } else {
          source = `import { tx } from "@/lib/i18n/translate";\n${source}`;
        }
      }

      writeFileSync(file, source, "utf8");
      changed.push(file.replace(frontendDir, ""));
      if (missing) unresolved.push(`${file.replace(frontendDir, "")}: ${missing}`);
    }
  }
}

console.log(`Updated ${changed.length} files.`);
if (unresolved.length) {
  console.log("Unresolved pairs:");
  for (const item of unresolved) console.log(item);
}
