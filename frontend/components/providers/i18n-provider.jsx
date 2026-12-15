import { jsx as _jsx } from "react/jsx-runtime";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { ensureMessages, languageTag, normalizeLanguage, setCurrentLanguage, translateKey, translateText, } from "@/lib/i18n/translate";
const I18nContext = createContext({
    language: "FR",
    setLanguage: () => undefined,
    t: (key) => key,
    tr: (value) => value,
});
const translatedAttributes = ["placeholder", "aria-label", "title", "alt"];
function shouldSkip(node) {
    const element = node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
    if (!element)
        return false;
    // <html translate="no"> only turns off the browser's page translator; the app still
    // translates its own text, so the page-level flag is not a reason to skip.
    const blocked = element.closest("script, style, [data-no-translate], [translate='no']");
    return Boolean(blocked && blocked !== document.documentElement);
}
function translateElement(element, language) {
    for (const attribute of translatedAttributes) {
        const value = element.getAttribute(attribute);
        if (!value)
            continue;
        const translated = translateText(value, language);
        if (translated !== value)
            element.setAttribute(attribute, translated);
    }
    if (element instanceof HTMLInputElement && ["button", "submit", "reset"].includes(element.type)) {
        const translated = translateText(element.value, language);
        if (translated !== element.value)
            element.value = translated;
    }
}
function translateDocument(language) {
    if (typeof document === "undefined")
        return;
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const nodes = [];
    while (walker.nextNode()) {
        const node = walker.currentNode;
        if (!node.nodeValue?.trim() || shouldSkip(node))
            continue;
        nodes.push(node);
    }
    for (const node of nodes) {
        const original = node.nodeValue ?? "";
        const translated = translateText(original, language);
        if (translated !== original)
            node.nodeValue = translated;
    }
    for (const element of Array.from(document.body.querySelectorAll("*"))) {
        if (shouldSkip(element))
            continue;
        translateElement(element, language);
    }
    const translatedTitle = translateText(document.title, language);
    if (translatedTitle !== document.title)
        document.title = translatedTitle;
}
function readCookieLanguage() {
    if (typeof document === "undefined")
        return "FR";
    const match = document.cookie.match(/(?:^|;\s*)(?:language|locale)=([^;]+)/);
    return normalizeLanguage(match?.[1]);
}
function readStoredLanguage() {
    if (typeof window === "undefined")
        return null;
    try {
        const raw = window.localStorage.getItem("cbs-auth-storage");
        if (!raw)
            return null;
        const parsed = JSON.parse(raw);
        const lang = parsed?.state?.user?.language;
        return lang ? normalizeLanguage(lang) : null;
    }
    catch {
        return null;
    }
}
export function I18nProvider({ children }) {
    const storedLanguage = useAuthStore((state) => state.user?.language);
    const updateLanguage = useAuthStore((state) => state.updateLanguage);
    const [cookieLanguage, setCookieLanguage] = useState("FR");
    const [messagesVersion, setMessagesVersion] = useState(0);
    const language = normalizeLanguage(storedLanguage ?? cookieLanguage);
    const languageRef = useRef(language);
    languageRef.current = language;
    useEffect(() => {
        const stored = readStoredLanguage();
        setCookieLanguage(stored || readCookieLanguage());
    }, []);
    useEffect(() => {
        let active = true;
        ensureMessages(language).then(() => {
            if (active)
                setMessagesVersion((v) => v + 1);
        });
        return () => {
            active = false;
        };
    }, [language]);
    useEffect(() => {
        setCurrentLanguage(language);
        document.documentElement.lang = language.toLowerCase();
        document.cookie = `language=${language}; path=/; max-age=31536000; sameSite=lax`;
        document.cookie = `locale=${language.toLowerCase()}; path=/; max-age=31536000; sameSite=lax`;
        translateDocument(language);
    }, [language, messagesVersion]);
    useEffect(() => {
        let frame = 0;
        const observer = new MutationObserver(() => {
            if (frame)
                cancelAnimationFrame(frame);
            frame = requestAnimationFrame(() => {
                frame = 0;
                translateDocument(languageRef.current);
            });
        });
        observer.observe(document.body, {
            subtree: true,
            childList: true,
            characterData: true,
            attributes: true,
            attributeFilter: [...translatedAttributes],
        });
        return () => {
            observer.disconnect();
            if (frame)
                cancelAnimationFrame(frame);
        };
    }, []);
    useEffect(() => {
        const nativeAlert = window.alert.bind(window);
        const nativeConfirm = window.confirm.bind(window);
        const nativePrompt = window.prompt.bind(window);
        window.alert = (message) => nativeAlert(translateText(String(message ?? ""), languageRef.current));
        window.confirm = (message) => nativeConfirm(translateText(String(message ?? ""), languageRef.current));
        window.prompt = (message, defaultValue) => nativePrompt(translateText(String(message ?? ""), languageRef.current), translateText(String(defaultValue ?? ""), languageRef.current));
        return () => {
            window.alert = nativeAlert;
            window.confirm = nativeConfirm;
            window.prompt = nativePrompt;
        };
    }, []);
    const setLanguage = useCallback((nextLanguage) => {
        const next = normalizeLanguage(nextLanguage);
        updateLanguage(next);
        languageRef.current = next;
        setCurrentLanguage(next);
        document.documentElement.lang = next.toLowerCase();
        document.cookie = `language=${next}; path=/; max-age=31536000; sameSite=lax`;
        document.cookie = `locale=${next.toLowerCase()}; path=/; max-age=31536000; sameSite=lax`;
        void ensureMessages(next).then(() => {
            translateDocument(next);
            setMessagesVersion((v) => v + 1);
        });
    }, [updateLanguage]);
    const t = useCallback((key) => {
        void messagesVersion;
        return translateKey(language, key);
    }, [language, messagesVersion]);
    const tr = useCallback((value) => {
        void messagesVersion;
        return translateText(value, language);
    }, [language, messagesVersion]);
    const value = useMemo(() => ({ language, setLanguage, t, tr }), [language, setLanguage, t, tr]);
    return _jsx(I18nContext.Provider, { value: value, children: children });
}
export function useI18n() {
    return useContext(I18nContext);
}
export { languageTag };
