import enMessages from "@/messages/en.json";
import frMessages from "@/messages/fr.json";
const messages = {
    EN: enMessages,
    FR: frMessages,
};
const englishToFrench = new Map();
const frenchToEnglish = new Map();
for (const key of Object.keys(enMessages)) {
    const english = enMessages[key];
    const french = frMessages[key] ?? english;
    if (!englishToFrench.has(english))
        englishToFrench.set(english, french);
    if (!frenchToEnglish.has(french))
        frenchToEnglish.set(french, english);
}
// Messages with placeholders ("{count} students passed", "Revoke ${school_name}?")
// also match text that was built at runtime. Each placeholder captures any
// text; the captured values are translated too when they have an exact pair.
const PLACEHOLDER = /\$?\{([\w.'[\]]+)\}/g;
function escapeRegExp(value) {
    return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
function compileTemplate(template) {
    const names = [];
    const parts = [];
    let source = "";
    let last = 0;
    for (const match of template.matchAll(PLACEHOLDER)) {
        parts.push(template.slice(last, match.index));
        source += escapeRegExp(template.slice(last, match.index));
        // {id} only matches digits and {word} a single word, so short templates
        // such as "Term {id}" cannot swallow unrelated text.
        source += match[1] === "id" ? "(\\d+)" : match[1] === "word" ? "([\\w-]+)" : "(.+?)";
        names.push(match[1]);
        last = match.index + match[0].length;
    }
    const tail = template.slice(last);
    source += escapeRegExp(tail);
    const literal = template.replace(PLACEHOLDER, "");
    if (!names.length || !/[A-Za-zÀ-ÿ]{2}/.test(literal))
        return null;
    // Cheap literal checks before running the regex.
    return { regex: new RegExp(`^${source}$`), names, template, prefix: parts[0], suffix: tail };
}
function fillTemplate(template, values) {
    return template.replace(PLACEHOLDER, (whole, name) => (name in values ? values[name] : whole));
}
const patterns = { EN: [], FR: [] };
for (const key of Object.keys(enMessages)) {
    const english = enMessages[key];
    const french = frMessages[key];
    if (!french || !english.includes("{"))
        continue;
    const en = compileTemplate(english);
    const fr = compileTemplate(french);
    if (!en || !fr)
        continue;
    const sameNames = en.names.length === fr.names.length && en.names.every((name) => fr.names.includes(name));
    if (!sameNames)
        continue;
    patterns.FR.push({ from: en, to: french });
    patterns.EN.push({ from: fr, to: english });
}
// Longest templates first, so specific sentences win over short fragments.
for (const list of Object.values(patterns))
    list.sort((a, b) => b.from.template.length - a.from.template.length);
const patternCache = { EN: new Map(), FR: new Map() };
function translateByPattern(core, language) {
    const cache = patternCache[language];
    if (cache.has(core))
        return cache.get(core);
    let result = null;
    const exact = language === "FR" ? englishToFrench : frenchToEnglish;
    for (const { from, to } of patterns[language]) {
        if (!core.startsWith(from.prefix) || !core.endsWith(from.suffix))
            continue;
        const match = from.regex.exec(core);
        if (!match)
            continue;
        const values = {};
        from.names.forEach((name, index) => {
            const value = match[index + 1];
            values[name] = exact.get(value.trim()) ?? value;
        });
        result = fillTemplate(to, values);
        break;
    }
    if (cache.size > 5000)
        cache.clear();
    cache.set(core, result);
    return result;
}
export function normalizeLanguage(value) {
    const normalized = value?.trim().toUpperCase();
    return normalized === "EN" || normalized === "ENGLISH" || normalized === "EN-US" ? "EN" : "FR";
}
export function languageTag(language) {
    return language === "FR" ? "fr-CM" : "en-GB";
}
export function translateKey(language, key) {
    return messages[language][key] ?? enMessages[key] ?? key;
}
let currentLanguage = "FR";
export function setCurrentLanguage(language) {
    currentLanguage = language;
}
export function tx(key) {
    return translateKey(currentLanguage, key);
}
export function translateText(value, language) {
    if (!value)
        return value;
    const match = value.match(/^(\s*)([\s\S]*?)(\s*)$/);
    if (!match)
        return value;
    const [, leading, core, trailing] = match;
    if (!core)
        return value;
    if (language === "FR") {
        if (frenchToEnglish.has(core))
            return value;
        const translated = englishToFrench.get(core) ?? translateByPattern(core, "FR");
        return translated && translated !== core ? `${leading}${translated}${trailing}` : value;
    }
    if (englishToFrench.has(core))
        return value;
    const translated = frenchToEnglish.get(core) ?? translateByPattern(core, "EN");
    return translated && translated !== core ? `${leading}${translated}${trailing}` : value;
}
export function translatePair(language, english, french) {
    return language === "FR" ? french : english;
}
