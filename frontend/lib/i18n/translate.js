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
        const translated = englishToFrench.get(core);
        return translated ? `${leading}${translated}${trailing}` : value;
    }
    if (englishToFrench.has(core))
        return value;
    const translated = frenchToEnglish.get(core);
    return translated ? `${leading}${translated}${trailing}` : value;
}
export function translatePair(language, english, french) {
    return language === "FR" ? french : english;
}
