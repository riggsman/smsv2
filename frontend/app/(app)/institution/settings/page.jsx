import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { Bell, CalendarDays, ClipboardList, RotateCcw, SlidersHorizontal } from "lucide-react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYears } from "@/lib/academic/current-year";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NotificationProviderCard } from "@/components/settings/notification-provider-card";
import { confirmDialog } from "@/lib/dialog";
const DATE_FIELDS = [
    "academic_year_start_date",
    "academic_year_end_date",
    "term_1_start_date",
    "term_1_end_date",
    "term_2_start_date",
    "term_2_end_date",
    "term_3_start_date",
    "term_3_end_date",
    "semester_1_start_date",
    "semester_1_end_date",
    "semester_2_start_date",
    "semester_2_end_date",
];
const TERM_FIELDS = [
    { fr: "Trimestre 1", en: "Term 1", start: "term_1_start_date", end: "term_1_end_date" },
    { fr: "Trimestre 2", en: "Term 2", start: "term_2_start_date", end: "term_2_end_date" },
    { fr: "Trimestre 3", en: "Term 3", start: "term_3_start_date", end: "term_3_end_date" },
];
const SEMESTER_FIELDS = [
    { fr: "Semestre 1", en: "Semester 1", start: "semester_1_start_date", end: "semester_1_end_date" },
    { fr: "Semestre 2", en: "Semester 2", start: "semester_2_start_date", end: "semester_2_end_date" },
];
function emptyCalendarForm() {
    return Object.fromEntries(DATE_FIELDS.map((field) => [field, ""]));
}
function formFromCalendar(calendar) {
    if (!calendar)
        return emptyCalendarForm();
    return Object.fromEntries(DATE_FIELDS.map((field) => [field, calendar[field] ?? ""]));
}
function savedAcademicYear(settings) {
    for (const key of ["academic_year", "current_academic_year"]) {
        const value = (settings[key] ?? "").trim();
        if (/^\d{4}-\d{4}$/.test(value))
            return value;
    }
    return "";
}
function yearText(value) {
    const text = String(value ?? "").trim();
    return /^\d{4}-\d{4}$/.test(text) ? text : "";
}
function compactYear(value) {
    const text = String(value ?? "").trim();
    if (!/^\d{4}$/.test(text))
        return "";
    const start = Number(text.slice(0, 2));
    const end = Number(text.slice(2));
    if (end !== (start + 1) % 100)
        return "";
    const startYear = 2000 + start;
    return `${startYear}-${startYear + 1}`;
}
function academicYearFromPair(key, value) {
    return yearText(value) || yearText(key) || compactYear(key);
}
export default function InstitutionSettingsPage() {
    const { user } = useAuthStore();
    const isFrench = user?.language !== "EN";
    const [rows, setRows] = useState([]);
    const [academicYear, setAcademicYear] = useState("");
    const [availableYears, setAvailableYears] = useState([]);
    const [markingYear, setMarkingYear] = useState("");
    const [audit, setAudit] = useState([]);
    const [newKey, setNewKey] = useState("");
    const [newValue, setNewValue] = useState("");
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [calendarData, setCalendarData] = useState({
        institution_type_code: null,
        period_type: "TERM",
        items: [],
    });
    const [selectedAcademicYear, setSelectedAcademicYear] = useState("");
    const [calendarForm, setCalendarForm] = useState(emptyCalendarForm);
    const [calendarSaving, setCalendarSaving] = useState(false);
    const [calendarResetting, setCalendarResetting] = useState(false);
    const [tab, setTab] = useState("calendar");
    const load = async () => {
        setLoading(true);
        setError(null);
        const catalog = await readInstitutionAcademicYears();
        const storedYear = catalog.academic_year;
        setAvailableYears(catalog.catalog || []);
        setAcademicYear(storedYear);
        setSelectedAcademicYear(storedYear);
        try {
            const [settings, entries, calendars] = await Promise.all([
                api.get("/institution/settings"),
                api.get("/institution/authorization/audit?limit=100"),
                api.get("/institution/academic-calendars"),
            ]);
            const year = savedAcademicYear(settings.settings) || storedYear;
            setAcademicYear(year);
            setSelectedAcademicYear(year);
            setRows(Object.entries(settings.settings)
                .filter(([key]) => key !== "academic_year" && key !== "current_academic_year")
                .map(([key, value]) => ({
                key,
                value: value ?? "",
            })));
            setAudit(entries);
            let items = calendars.items ?? [];
            let selected = items.find((item) => item.academic_year === year);
            if (year && !selected) {
                try {
                    selected = await api.get(`/institution/academic-calendars/${encodeURIComponent(year)}`);
                    items = [...items, selected];
                }
                catch {
                    selected = null;
                }
            }
            setCalendarData({ ...calendars, items });
            setCalendarForm(formFromCalendar(selected?.effective ?? null));
        }
        catch (e) {
            setError(e.message || "Unable to load institution settings");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        load();
    }, []);
    const addRow = (event) => {
        event.preventDefault();
        const key = newKey.trim();
        if (!key)
            return;
        const discovered = academicYearFromPair(key, newValue);
        if (key === "academic_year" || key === "current_academic_year") {
            setAcademicYear(discovered || newValue.trim());
            setNewKey("");
            setNewValue("");
            setError(null);
            return;
        }
        if (rows.some((row) => row.key === key)) {
            setError(tx("platform.that-key-already-exists"));
            return;
        }
        if (discovered)
            setAcademicYear(discovered);
        setRows((current) => [...current, { key, value: newValue }]);
        setNewKey("");
        setNewValue("");
        setError(null);
    };
    const updateRow = (key, value) => {
        setRows((current) => current.map((row) => (row.key === key ? { ...row, value } : row)));
    };
    const removeRow = (key) => {
        setRows((current) => current.filter((row) => row.key !== key));
    };
    const save = async () => {
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const pendingKey = newKey.trim();
            const pendingRows = pendingKey && !rows.some((row) => row.key === pendingKey)
                ? [...rows, { key: pendingKey, value: newValue }]
                : rows;
            const pendingYear = pendingKey ? academicYearFromPair(pendingKey, newValue) : "";
            const discovered = pendingRows.reduce((found, row) => found || academicYearFromPair(row.key, row.value), "");
            const year = pendingYear || academicYear.trim() || discovered;
            if (year && !/^\d{4}-\d{4}$/.test(year))
                throw new Error(tx("common.academic-year-must-use-yyyy-yyyy-format"));
            const settings = Object.fromEntries(pendingRows
                .filter((row) => row.key !== "academic_year" && row.key !== "current_academic_year")
                .map((row) => [row.key, row.value]));
            if (year)
                settings.academic_year = year;
            await api.put("/institution/settings", { settings });
            setNewKey("");
            setNewValue("");
            setMessage(tx("platform.settings-saved"));
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to save institution settings");
        }
        finally {
            setSaving(false);
        }
    };
    const markCurrent = async (year) => {
        setMarkingYear(year);
        setError(null);
        setMessage(null);
        try {
            await api.put("/institution/academic-year", { academic_year: year });
            setAcademicYear(year);
            setSelectedAcademicYear(year);
            setMessage(isFrench ? `${year} est l'année en cours.` : `${year} is the current academic year.`);
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to mark the academic year as current");
        }
        finally {
            setMarkingYear("");
        }
    };
    const selectedCalendar = calendarData.items.find((item) => item.academic_year === selectedAcademicYear);
    const university = isUniversityInstitution(calendarData.institution_type_code || user?.institutionTypeCode);
    const updateCalendarField = (field, value) => {
        setCalendarForm((current) => ({ ...current, [field]: value }));
    };
    const selectCalendarYear = async (value) => {
        setSelectedAcademicYear(value);
        const year = value.trim();
        if (!/^\d{4}-\d{4}$/.test(year))
            return;
        const known = calendarData.items.find((item) => item.academic_year === year);
        if (known) {
            setCalendarForm(formFromCalendar(known.effective ?? null));
            return;
        }
        try {
            const selected = await api.get(`/institution/academic-calendars/${encodeURIComponent(year)}`);
            setCalendarData((current) => ({
                ...current,
                items: [...current.items.filter((item) => item.academic_year !== year), selected],
            }));
            setCalendarForm(formFromCalendar(selected?.effective ?? null));
        }
        catch {
            setCalendarForm(emptyCalendarForm());
        }
    };
    const saveCalendar = async () => {
        setCalendarSaving(true);
        setError(null);
        setMessage(null);
        try {
            const year = selectedAcademicYear.trim();
            if (!/^\d{4}-\d{4}$/.test(year)) {
                throw new Error(tx("common.academic-year-must-use-yyyy-yyyy-format"));
            }
            const universityCalendar = isUniversityInstitution(calendarData.institution_type_code || user?.institutionTypeCode);
            const payload = Object.fromEntries(DATE_FIELDS.map((field) => {
                const hidden = (universityCalendar && field.startsWith("term_")) ||
                    (!universityCalendar && field.startsWith("semester_"));
                return [field, hidden ? null : calendarForm[field] || null];
            }));
            await api.put(`/institution/academic-calendars/${year}`, payload);
            setMessage(tx("academic.institution-academic-calendar-saved"));
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to save academic calendar");
        }
        finally {
            setCalendarSaving(false);
        }
    };
    const resetCalendar = async () => {
        if (!selectedCalendar?.has_override)
            return;
        const confirmed = await confirmDialog({
            title: isFrench ? "Retirer la surcharge du calendrier ?" : "Remove the calendar override?",
            message: isFrench
                ? `Retirer la surcharge ${selectedAcademicYear} et revenir au calendrier de la plateforme ?`
                : `Remove the ${selectedAcademicYear} override and return to the platform calendar?`,
            tone: "warning",
            confirmLabel: isFrench ? "Retirer la surcharge" : "Remove override",
            cancelLabel: isFrench ? "Annuler" : "Cancel",
        });
        if (!confirmed)
            return;
        setCalendarResetting(true);
        setError(null);
        setMessage(null);
        try {
            await api.delete(`/institution/academic-calendars/${selectedAcademicYear}`);
            setMessage(tx("academic.override-removed-the-platform-calendar-is-applied-again"));
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to reset academic calendar");
        }
        finally {
            setCalendarResetting(false);
        }
    };
    const renderCalendarDate = (field, label) => (_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: field, children: label }), _jsx(Input, { id: field, type: "date", value: calendarForm[field], onChange: (event) => updateCalendarField(field, event.target.value) })] }));
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: tx("common.configuration") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("platform.institution-specific-settings-and-authorization-change-history") })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), message && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: message })), _jsx("div", { className: "overflow-x-auto border-b border-gray-200", children: _jsx("div", { role: "tablist", "aria-label": tx("common.configuration"), className: "flex min-w-max gap-1", children: [
                        ["calendar", tx("academic.academic-calendar"), CalendarDays],
                        ["settings", tx("common.settings"), SlidersHorizontal],
                        ["notifications", tx("notifications.notification-providers"), Bell],
                        ["audit", tx("common.authorization-audit"), ClipboardList],
                    ].map(([key, label, Icon]) => {
                        const selected = tab === key;
                        const count = key === "settings" ? rows.length : key === "audit" ? audit.length : null;
                        return (_jsxs("button", { type: "button", role: "tab", id: `settings-tab-${key}`, "aria-selected": selected, "aria-controls": `settings-panel-${key}`, onClick: () => setTab(key), className: `inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors ${selected
                                ? "border-primary text-primary"
                                : "border-transparent text-gray-500 hover:border-gray-300 hover:text-gray-800"}`, children: [_jsx(Icon, { className: "h-4 w-4", "aria-hidden": "true" }), label, count != null && !loading ? (_jsx("span", { className: `rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${selected ? "bg-primary/10 text-primary" : "bg-gray-100 text-gray-600"}`, children: count })) : null] }, key));
                    }) }) }), _jsx("div", { role: "tabpanel", id: "settings-panel-calendar", "aria-labelledby": "settings-tab-calendar", hidden: tab !== "calendar", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-3", children: [_jsxs(CardTitle, { className: "flex items-center gap-2", children: [_jsx(CalendarDays, { className: "h-4 w-4" }), tx("academic.academic-calendar")] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx(Badge, { variant: "outline", children: university ? tx("common.semesters") : tx("common.terms") }), _jsx(Badge, { variant: selectedCalendar?.source === "INSTITUTION"
                                                    ? "default"
                                                    : selectedCalendar?.source === "PLATFORM"
                                                        ? "secondary"
                                                        : "outline", children: selectedCalendar?.source === "INSTITUTION"
                                                    ? tx("academic.institution-override")
                                                    : selectedCalendar?.source === "PLATFORM"
                                                        ? tx("academic.inherited-from-platform")
                                                        : tx("common.not-configured") })] })] }) }), _jsxs(CardContent, { className: "space-y-5", children: [_jsx("p", { className: "text-sm text-gray-500", children: university
                                        ? isFrench
                                            ? "Configurez les dates de l'année académique et des semestres. Sans surcharge, les valeurs de la plateforme s'appliquent automatiquement."
                                            : "Configure academic-year and semester dates. Without an override, platform values apply automatically."
                                        : isFrench
                                            ? "Configurez les dates de l'année académique et des trimestres. Sans surcharge, les valeurs de la plateforme s'appliquent automatiquement."
                                            : "Configure academic-year and term dates. Without an override, platform values apply automatically." }), _jsxs("div", { className: "max-w-sm space-y-1", children: [_jsx(Label, { htmlFor: "institution-academic-year", children: tx("common.academic-year") }), _jsx(Input, { id: "institution-academic-year", value: selectedAcademicYear, onChange: (event) => selectCalendarYear(event.target.value), placeholder: "2026-2027", maxLength: 9 }), _jsx("p", { className: "text-xs text-gray-500", children: isFrench
                                                ? "Enregistrée dans la base lorsque le calendrier est sauvegardé."
                                                : "Saved in the database when the calendar is saved." })] }), _jsxs("div", { className: "space-y-2", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("academic.current-academic-year") }), _jsx("p", { className: "text-xs text-gray-500", children: tx("academic.only-the-current-academic-year-is-shown") }), availableYears.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.not-configured") })) : availableYears.map((year) => (_jsxs("div", { className: "flex items-center justify-between gap-3 rounded-md border border-gray-200 px-3 py-2", children: [_jsxs("span", { className: "font-medium text-gray-900", children: [year, year === academicYear ? (_jsx(Badge, { className: "ml-2", children: tx("academic.current") })) : null] }), year === academicYear ? null : (_jsx(Button, { type: "button", variant: "outline", size: "sm", disabled: markingYear === year, onClick: () => markCurrent(year), children: markingYear === year ? tx("common.saving") : tx("academic.mark-as-current") }))] }, year)))] }), selectedCalendar?.source === "PLATFORM" && (_jsx("div", { className: "rounded-md border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-800", children: tx("academic.these-dates-are-inherited-from-the-platform-save-to-create") })), selectedCalendar?.source === "NONE" && (_jsx("div", { className: "rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800", children: tx("academic.no-platform-calendar-or-override-exists-for-this-year-enter") })), _jsxs("section", { className: "space-y-3", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.academic-year") }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderCalendarDate("academic_year_start_date", tx("common.start-date")), renderCalendarDate("academic_year_end_date", tx("common.end-date"))] })] }), !university && (_jsxs("section", { className: "space-y-3", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.terms") }), _jsx("div", { className: "space-y-3", children: TERM_FIELDS.map((period) => (_jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderCalendarDate(period.start, `${isFrench ? period.fr : period.en} - ${tx("common.start")}`), renderCalendarDate(period.end, `${isFrench ? period.fr : period.en} - ${tx("common.end")}`)] }, period.start))) })] })), university && (_jsxs("section", { className: "space-y-3", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.semesters") }), _jsx("div", { className: "space-y-3", children: SEMESTER_FIELDS.map((period) => (_jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderCalendarDate(period.start, `${isFrench ? period.fr : period.en} - ${tx("common.start")}`), renderCalendarDate(period.end, `${isFrench ? period.fr : period.en} - ${tx("common.end")}`)] }, period.start))) })] })), _jsxs("div", { className: "flex flex-wrap gap-2 border-t border-gray-100 pt-4", children: [_jsx(Button, { type: "button", onClick: saveCalendar, disabled: calendarSaving, children: calendarSaving
                                                ? tx("common.saving")
                                                : tx("common.save-calendar") }), _jsxs(Button, { type: "button", variant: "outline", onClick: resetCalendar, disabled: !selectedCalendar?.has_override || calendarResetting, children: [_jsx(RotateCcw, { className: "mr-2 h-4 w-4" }), calendarResetting
                                                    ? tx("common.resetting")
                                                    : tx("common.reset-to-platform-calendar")] })] })] })] }) }), _jsx("div", { role: "tabpanel", id: "settings-panel-settings", "aria-labelledby": "settings-tab-settings", hidden: tab !== "settings", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.settings") }) }), _jsxs(CardContent, { className: "space-y-4", children: [_jsxs("div", { className: "max-w-sm space-y-1", children: [_jsx(Label, { htmlFor: "institution-setting-academic-year", children: tx("common.academic-year") }), _jsx(Input, { id: "institution-setting-academic-year", value: academicYear, readOnly: true, placeholder: "2026-2027", maxLength: 9, className: "bg-gray-50" }), _jsx("p", { className: "text-xs text-gray-500", children: tx("academic.only-the-current-academic-year-is-shown") })] }), _jsxs("form", { onSubmit: addRow, className: "flex flex-col gap-3 sm:flex-row sm:items-end", children: [_jsxs("div", { className: "flex-1 space-y-1", children: [_jsx(Label, { htmlFor: "setting-key", children: tx("common.key") }), _jsx(Input, { id: "setting-key", value: newKey, onChange: (event) => setNewKey(event.target.value), placeholder: "academic_year", maxLength: 100 })] }), _jsxs("div", { className: "flex-1 space-y-1", children: [_jsx(Label, { htmlFor: "setting-value", children: tx("common.value") }), _jsx(Input, { id: "setting-value", value: newValue, onChange: (event) => setNewValue(event.target.value), placeholder: "2025-2026" })] }), _jsx(Button, { type: "submit", variant: "outline", disabled: !newKey.trim(), children: tx("common.add") })] }), loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : (_jsxs("div", { className: "space-y-2", children: [rows.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.no-settings-yet") })) : rows.map((row) => (_jsxs("div", { className: "flex flex-col gap-2 rounded-md border border-gray-200 p-3 sm:flex-row sm:items-center", children: [_jsx("span", { className: "w-full font-mono text-xs text-gray-600 sm:w-56", children: row.key }), _jsx(Input, { value: row.value, onChange: (event) => updateRow(row.key, event.target.value), className: "flex-1" }), _jsx(Button, { type: "button", variant: "outline", size: "sm", onClick: () => removeRow(row.key), children: tx("common.remove") })] }, row.key))), _jsx(Button, { type: "button", onClick: save, disabled: saving, children: saving
                                                ? tx("common.saving")
                                                : tx("common.save") })] }))] })] }) }), _jsx("div", { role: "tabpanel", id: "settings-panel-notifications", "aria-labelledby": "settings-tab-notifications", hidden: tab !== "notifications", children: _jsx(NotificationProviderCard, {}) }), _jsx("div", { role: "tabpanel", id: "settings-panel-audit", "aria-labelledby": "settings-tab-audit", hidden: tab !== "audit", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.authorization-audit") }) }), _jsx(CardContent, { children: loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : audit.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.no-audit-entries-yet") })) : (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-left text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: tx("subscription.action") }), _jsx("th", { className: "px-3 py-2", children: tx("common.entity-2") }), _jsx("th", { className: "px-3 py-2", children: tx("common.actor") }), _jsx("th", { className: "px-3 py-2", children: tx("common.when") })] }) }), _jsx("tbody", { children: audit.map((entry) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsxs("td", { className: "px-3 py-2", children: [_jsxs("div", { className: "font-medium text-gray-900", children: [entry.action, entry.by_platform ? _jsx("span", { className: "ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-amber-800", children: tx("common.platform-administration") }) : null] }), entry.reason && (_jsx("div", { className: "text-xs text-gray-500", children: entry.reason }))] }), _jsxs("td", { className: "px-3 py-2 text-xs text-gray-600", children: [entry.entity_type, entry.entity_id ? ` #${entry.entity_id}` : ""] }), _jsx("td", { className: "px-3 py-2 text-xs text-gray-600", children: entry.actor_id ?? "-" }), _jsx("td", { className: "px-3 py-2 text-xs text-gray-600", children: entry.created_at
                                                            ? new Date(entry.created_at).toLocaleString()
                                                            : "-" })] }, entry.id))) })] }) })) })] }) })] }));
}
