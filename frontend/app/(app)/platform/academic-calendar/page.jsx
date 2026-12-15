import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useState } from "react";
import { CalendarDays, GraduationCap, Plus, Trash2 } from "lucide-react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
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
    {
        label: { fr: "Trimestre 1", en: "Term 1" },
        start: "term_1_start_date",
        end: "term_1_end_date",
    },
    {
        label: { fr: "Trimestre 2", en: "Term 2" },
        start: "term_2_start_date",
        end: "term_2_end_date",
    },
    {
        label: { fr: "Trimestre 3", en: "Term 3" },
        start: "term_3_start_date",
        end: "term_3_end_date",
    },
];
const SEMESTER_FIELDS = [
    {
        label: { fr: "Semestre 1", en: "Semester 1" },
        start: "semester_1_start_date",
        end: "semester_1_end_date",
    },
    {
        label: { fr: "Semestre 2", en: "Semester 2" },
        start: "semester_2_start_date",
        end: "semester_2_end_date",
    },
];
function defaultYear() {
    const now = new Date();
    const start = now.getMonth() >= 7 ? now.getFullYear() : now.getFullYear() - 1;
    return `${start}-${start + 1}`;
}
function defaultForm(academicYear) {
    const startYear = Number(academicYear.slice(0, 4));
    return {
        academic_year_start_date: `${startYear}-09-01`,
        academic_year_end_date: `${startYear + 1}-06-30`,
        term_1_start_date: `${startYear}-09-01`,
        term_1_end_date: `${startYear}-12-20`,
        term_2_start_date: `${startYear + 1}-01-05`,
        term_2_end_date: `${startYear + 1}-03-31`,
        term_3_start_date: `${startYear + 1}-04-10`,
        term_3_end_date: `${startYear + 1}-06-30`,
        semester_1_start_date: `${startYear}-09-01`,
        semester_1_end_date: `${startYear + 1}-01-31`,
        semester_2_start_date: `${startYear + 1}-02-01`,
        semester_2_end_date: `${startYear + 1}-06-30`,
    };
}
function emptyForm() {
    return Object.fromEntries(DATE_FIELDS.map((field) => [field, ""]));
}
function formFromCalendar(calendar) {
    return Object.fromEntries(DATE_FIELDS.map((field) => [field, calendar[field] ?? ""]));
}
export default function PlatformAcademicCalendarPage() {
    const { user } = useAuthStore();
    const isFrench = user?.language !== "EN";
    const [calendars, setCalendars] = useState([]);
    const [selectedYear, setSelectedYear] = useState("");
    const [academicYear, setAcademicYear] = useState(defaultYear());
    const [form, setForm] = useState(() => defaultForm(defaultYear()));
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [deleting, setDeleting] = useState(false);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const selectedCalendar = useMemo(() => calendars.find((calendar) => calendar.academic_year === selectedYear) ?? null, [calendars, selectedYear]);
    const isNew = selectedCalendar === null;
    const load = async (preferredYear) => {
        setLoading(true);
        setError(null);
        try {
            const items = await api.get("/platform/academic-calendars");
            setCalendars(items);
            const nextYear = preferredYear ||
                (items.some((item) => item.academic_year === selectedYear)
                    ? selectedYear
                    : items[0]?.academic_year ?? defaultYear());
            setSelectedYear(nextYear);
            const nextCalendar = items.find((item) => item.academic_year === nextYear);
            if (nextCalendar) {
                setAcademicYear(nextCalendar.academic_year);
                setForm(formFromCalendar(nextCalendar));
            }
            else {
                setAcademicYear(nextYear);
                setForm(defaultForm(nextYear));
            }
        }
        catch (e) {
            setError(e.message || "Unable to load academic calendars");
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        void load();
    }, []);
    const chooseCalendar = (year) => {
        setNotice(null);
        setError(null);
        if (year === "__new__") {
            const next = defaultYear();
            setSelectedYear("");
            setAcademicYear(next);
            setForm(defaultForm(next));
            return;
        }
        const calendar = calendars.find((item) => item.academic_year === year);
        if (!calendar)
            return;
        setSelectedYear(year);
        setAcademicYear(calendar.academic_year);
        setForm(formFromCalendar(calendar));
    };
    const startNew = () => {
        setNotice(null);
        setError(null);
        const next = defaultYear();
        setSelectedYear("");
        setAcademicYear(next);
        setForm(defaultForm(next));
    };
    const update = (field, value) => {
        setForm((current) => ({ ...current, [field]: value }));
    };
    const save = async () => {
        setSaving(true);
        setError(null);
        setNotice(null);
        try {
            const year = academicYear.trim();
            if (!/^\d{4}-\d{4}$/.test(year)) {
                throw new Error(tx("common.academic-year-must-use-yyyy-yyyy-format"));
            }
            if (!form.academic_year_start_date || !form.academic_year_end_date) {
                throw new Error(tx("validation.academic-year-start-and-end-dates-are-required"));
            }
            const payload = Object.fromEntries(DATE_FIELDS.map((field) => [field, form[field] || null]));
            const saved = await api.put(`/platform/academic-calendars/${year}`, payload);
            setNotice(tx("academic.academic-calendar-saved"));
            await load(saved.academic_year);
        }
        catch (e) {
            setError(e.message || "Unable to save academic calendar");
        }
        finally {
            setSaving(false);
        }
    };
    const remove = async () => {
        if (!selectedCalendar)
            return;
        const confirmed = await confirmDialog({
            title: isFrench ? `Supprimer le calendrier ${selectedCalendar.academic_year} ?` : `Delete the ${selectedCalendar.academic_year} calendar?`,
            message: isFrench
                ? "Les établissements qui n'ont pas de surcharge reviendront à l'absence de calendrier."
                : "Institutions without overrides will lose inherited dates.",
            tone: "danger",
            confirmLabel: isFrench ? "Supprimer" : "Delete calendar",
            cancelLabel: isFrench ? "Annuler" : "Cancel",
        });
        if (!confirmed)
            return;
        setDeleting(true);
        setError(null);
        setNotice(null);
        try {
            await api.delete(`/platform/academic-calendars/${selectedCalendar.academic_year}`);
            setNotice(tx("platform.calendar-deleted"));
            await load();
        }
        catch (e) {
            setError(e.message || "Unable to delete academic calendar");
        }
        finally {
            setDeleting(false);
        }
    };
    const renderDateField = (field, label) => (_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: field, children: label }), _jsx(Input, { id: field, type: "date", value: form[field], onChange: (event) => update(field, event.target.value) })] }));
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold text-gray-900", children: tx("academic.academic-calendar") }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: tx("academic.define-default-dates-for-each-academic-year-terms-and-semesters") })] }), error && (_jsx("div", { className: "rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700", children: error })), notice && (_jsx("div", { className: "rounded-md border border-green-200 bg-green-50 px-4 py-3 text-sm text-green-700", children: notice })), _jsx("div", { className: "rounded-lg border border-blue-100 bg-blue-50 p-4 text-sm text-blue-900", children: _jsxs("div", { className: "flex items-start gap-3", children: [_jsx(GraduationCap, { className: "mt-0.5 h-5 w-5 shrink-0" }), _jsx("p", { children: tx("academic.institutions-inherit-these-dates-until-they-save-their-own-override") })] }) }), _jsxs("div", { className: "grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { className: "flex items-center gap-2 text-base", children: [_jsx(CalendarDays, { className: "h-4 w-4" }), tx("academic.configured-years")] }) }), _jsxs(CardContent, { className: "space-y-3", children: [_jsxs(Button, { type: "button", variant: "outline", className: "w-full", onClick: startNew, children: [_jsx(Plus, { className: "mr-2 h-4 w-4" }), tx("academic.new-academic-year")] }), loading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading") })) : calendars.length === 0 ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("academic.no-default-calendars-yet") })) : (_jsx("div", { className: "space-y-2", children: calendars.map((calendar) => (_jsxs("button", { type: "button", onClick: () => chooseCalendar(calendar.academic_year), className: `flex w-full items-center justify-between rounded-md border px-3 py-2 text-left text-sm transition-colors ${selectedYear === calendar.academic_year
                                                ? "border-blue-300 bg-blue-50 text-blue-900"
                                                : "border-gray-200 hover:bg-gray-50"}`, children: [_jsx("span", { className: "font-medium", children: calendar.academic_year }), _jsx(Badge, { variant: "outline", children: tx("common.default") })] }, calendar.academic_year))) }))] })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex flex-wrap items-center justify-between gap-3", children: [_jsx(CardTitle, { className: "text-base", children: isNew
                                                ? tx("common.new-calendar")
                                                : `${tx("common.calendar")} ${selectedCalendar?.academic_year}` }), selectedCalendar && (_jsxs(Button, { type: "button", variant: "outline", size: "sm", onClick: remove, disabled: deleting, children: [_jsx(Trash2, { className: "mr-2 h-4 w-4" }), deleting
                                                    ? tx("common.deleting")
                                                    : tx("common.delete")] }))] }) }), _jsxs(CardContent, { className: "space-y-6", children: [_jsxs("div", { className: "max-w-xs space-y-1", children: [_jsx(Label, { htmlFor: "academic-year", children: tx("common.academic-year") }), _jsx(Input, { id: "academic-year", value: academicYear, onChange: (event) => setAcademicYear(event.target.value), placeholder: "2026-2027", disabled: !isNew, maxLength: 20 }), _jsx("p", { className: "text-xs text-gray-500", children: tx("common.yyyy-yyyy-format") })] }), _jsxs("section", { className: "space-y-3", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.academic-year") }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderDateField("academic_year_start_date", tx("common.start-date")), renderDateField("academic_year_end_date", tx("common.end-date"))] })] }), _jsxs("section", { className: "space-y-3", children: [_jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.terms") }), _jsx(Badge, { variant: "secondary", children: tx("common.primary-secondary-technical") })] }), _jsx("div", { className: "space-y-3", children: TERM_FIELDS.map((period) => (_jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderDateField(period.start, `${isFrench ? period.label.fr : period.label.en} - ${tx("common.start")}`), renderDateField(period.end, `${isFrench ? period.label.fr : period.label.en} - ${tx("common.end")}`)] }, period.start))) })] }), _jsxs("section", { className: "space-y-3", children: [_jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx("h3", { className: "text-sm font-semibold text-gray-900", children: tx("common.semesters") }), _jsx(Badge, { variant: "secondary", children: tx("auth.higher-education") })] }), _jsx("div", { className: "space-y-3", children: SEMESTER_FIELDS.map((period) => (_jsxs("div", { className: "grid gap-4 sm:grid-cols-2", children: [renderDateField(period.start, `${isFrench ? period.label.fr : period.label.en} - ${tx("common.start")}`), renderDateField(period.end, `${isFrench ? period.label.fr : period.label.en} - ${tx("common.end")}`)] }, period.start))) })] }), _jsxs("div", { className: "flex flex-wrap gap-2 border-t border-gray-100 pt-4", children: [_jsx(Button, { type: "button", onClick: save, disabled: saving, children: saving
                                                    ? tx("common.saving")
                                                    : tx("common.save-calendar") }), _jsx(Button, { type: "button", variant: "outline", onClick: () => {
                                                    if (selectedCalendar) {
                                                        setForm(formFromCalendar(selectedCalendar));
                                                        setAcademicYear(selectedCalendar.academic_year);
                                                    }
                                                    else {
                                                        setForm(defaultForm(academicYear));
                                                    }
                                                    setError(null);
                                                    setNotice(null);
                                                }, children: tx("common.discard-changes") })] })] })] })] })] }));
}
