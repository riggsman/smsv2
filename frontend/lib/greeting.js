import { useEffect, useState } from "react";

// Greeting for the viewer's local time: morning before 12:00, afternoon
// until 17:00, evening after that.
export function greetingFor(date = new Date()) {
    const hour = date.getHours();
    if (hour < 12)
        return "Good morning";
    if (hour < 17)
        return "Good afternoon";
    return "Good evening";
}

// Keeps the greeting in step with the clock while a dashboard stays open,
// refreshes it when the tab is shown again, and updates when the language changes.
export function useGreeting() {
    const [greeting, setGreeting] = useState(() => greetingFor());
    useEffect(() => {
        const refresh = () => setGreeting(greetingFor());
        const timer = window.setInterval(refresh, 60 * 1000);
        const onVisible = () => {
            if (document.visibilityState === "visible")
                refresh();
        };
        const langObserver = new MutationObserver(refresh);
        langObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["lang"] });
        document.addEventListener("visibilitychange", onVisible);
        window.addEventListener("focus", refresh);
        return () => {
            window.clearInterval(timer);
            langObserver.disconnect();
            document.removeEventListener("visibilitychange", onVisible);
            window.removeEventListener("focus", refresh);
        };
    }, []);
    return greeting;
}
