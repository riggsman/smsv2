import enMessages from "@/messages/en.json";
import frMessages from "@/messages/fr.json";

const I18N_CACHE_PREFIX = "cbs-i18n:";
const I18N_VERSION = "1";
const DEFAULT_MESSAGES = {
    EN: enMessages,
    FR: frMessages,
};

function normalizeLanguage(value) {
    const normalized = value?.trim().toUpperCase();
    return normalized === "EN" || normalized === "ENGLISH" || normalized === "EN-US" ? "EN" : "FR";
}

function cacheKey(language) {
    return `${I18N_CACHE_PREFIX}${language}`;
}

function readCache(language) {
    if (typeof window === "undefined")
        return null;
    try {
        const raw = window.localStorage.getItem(cacheKey(language));
        if (!raw)
            return null;
        const parsed = JSON.parse(raw);
        if (parsed?.version !== I18N_VERSION || typeof parsed?.messages !== "object" || !parsed.messages)
            return null;
        return parsed.messages;
    }
    catch {
        return null;
    }
}

function writeCache(language, data) {
    if (typeof window === "undefined")
        return;
    try {
        window.localStorage.setItem(cacheKey(language), JSON.stringify({
            version: I18N_VERSION,
            language,
            updatedAt: new Date().toISOString(),
            messages: data,
        }));
    }
    catch {
        // Ignore storage quota/private mode failures and keep in-memory messages.
    }
}

let messages = {
    EN: readCache("EN") || enMessages,
    FR: readCache("FR") || frMessages,
};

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
        source += match[1] === "id" ? "(\\d+)" : match[1] === "word" ? "([\\w-]+)" : "(.+?)";
        names.push(match[1]);
        last = match.index + match[0].length;
    }
    const tail = template.slice(last);
    source += escapeRegExp(tail);
    const literal = template.replace(PLACEHOLDER, "");
    if (!names.length || !/[A-Za-zÀ-ÿ]{2}/.test(literal))
        return null;
    return { regex: new RegExp(`^${source}$`), names, template, prefix: parts[0], suffix: tail };
}
function fillTemplate(template, values) {
    return template.replace(PLACEHOLDER, (whole, name) => (name in values ? values[name] : whole));
}

let englishToFrench = new Map();
let frenchToEnglish = new Map();
let patterns = { EN: [], FR: [] };
let patternCache = { EN: new Map(), FR: new Map() };

function buildIndexes() {
    englishToFrench = new Map();
    frenchToEnglish = new Map();
    patterns = { EN: [], FR: [] };
    patternCache = { EN: new Map(), FR: new Map() };
    const source = messages.EN && Object.keys(messages.EN).length ? messages.EN : enMessages;
    for (const key of Object.keys(source)) {
        const english = source[key];
        const french = (messages.FR && messages.FR[key]) ?? frMessages[key] ?? english;
        if (!englishToFrench.has(english))
            englishToFrench.set(english, french);
        if (!frenchToEnglish.has(french))
            frenchToEnglish.set(french, english);
    }
    for (const key of Object.keys(source)) {
        const english = source[key];
        const french = (messages.FR && messages.FR[key]) ?? frMessages[key];
        if (!french || !String(english).includes("{"))
            continue;
        const en = compileTemplate(String(english));
        const fr = compileTemplate(String(french));
        if (!en || !fr)
            continue;
        const sameNames = en.names.length === fr.names.length && en.names.every((name) => fr.names.includes(name));
        if (!sameNames)
            continue;
        patterns.FR.push({ from: en, to: french });
        patterns.EN.push({ from: fr, to: english });
    }
    for (const list of Object.values(patterns))
        list.sort((a, b) => b.from.template.length - a.from.template.length);
}

buildIndexes();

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

export { normalizeLanguage };

export function languageTag(language) {
    return language === "FR" ? "fr-CM" : "en-GB";
}

export function getMessages(language) {
    const lang = normalizeLanguage(language);
    return messages[lang] || DEFAULT_MESSAGES[lang];
}

export function hasCachedMessages(language) {
    const lang = normalizeLanguage(language);
    return Boolean(readCache(lang));
}

export function setMessages(language, data) {
    const lang = normalizeLanguage(language);
    if (!data || typeof data !== "object")
        return;
    messages[lang] = data;
    writeCache(lang, data);
    buildIndexes();
}

export async function ensureMessages(language, options = {}) {
    const lang = normalizeLanguage(language);
    const force = options.force === true;
    if (!force && readCache(lang)) {
        const cached = readCache(lang);
        if (cached && messages[lang] !== cached) {
            messages[lang] = cached;
            buildIndexes();
        }
        return { language: lang, source: "cache" };
    }
    if (typeof window === "undefined")
        return { language: lang, source: "bundled" };
    try {
        const response = await fetch(`/i18n/${lang.toLowerCase()}.json`, { cache: "no-store" });
        if (!response.ok)
            throw new Error(`Failed to load ${lang} messages`);
        const data = await response.json();
        if (data && typeof data === "object") {
            setMessages(lang, data);
            return { language: lang, source: "network" };
        }
    }
    catch {
        // Fall back to bundled/default messages.
    }
    if (!messages[lang])
        messages[lang] = DEFAULT_MESSAGES[lang];
    buildIndexes();
    return { language: lang, source: "bundled" };
}

export function translateKey(language, key) {
    const lang = normalizeLanguage(language);
    return (messages[lang] && messages[lang][key]) ?? enMessages[key] ?? key;
}

let currentLanguage = "FR";
export function setCurrentLanguage(language) {
    currentLanguage = normalizeLanguage(language);
}
export function getCurrentLanguage() {
    return currentLanguage;
}
export function tx(key) {
    return translateKey(currentLanguage, key);
}
export function translateText(value, language) {
    if (!value)
        return value;
    const match = String(value).match(/^(\s*)([\s\S]*?)(\s*)$/);
    if (!match)
        return value;
    const [, leading, core, trailing] = match;
    if (!core)
        return value;
    const lang = normalizeLanguage(language);
    if (lang === "FR") {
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
    return normalizeLanguage(language) === "FR" ? french : english;
}
