import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { Button } from "@/components/ui/button";

const DAY_KEYS = [
    null,
    "common.monday",
    "common.tuesday",
    "common.wednesday",
    "common.thursday",
    "common.friday",
    "common.saturday",
    "common.sunday",
];

export function lessonClock(value) {
    if (value == null || value === "")
        return "";
    const match = String(value).match(/(\d{2}):(\d{2})/);
    return match ? `${match[1]}:${match[2]}` : String(value);
}

export function normalizeSlot(slot) {
    const className = [slot.class_name, slot.stream_name].filter(Boolean).join(" ");
    return {
        id: slot.id,
        day: Number(slot.day),
        start: lessonClock(slot.start),
        end: lessonClock(slot.end),
        subject: slot.subject_name || slot.subject || (slot.subject_id != null ? `Subject ${slot.subject_id}` : "Lesson"),
        className,
        teacher: slot.teacher_name || (slot.teacher_id != null ? `Teacher ${slot.teacher_id}` : ""),
        swapped: Boolean(slot.swapped),
    };
}

function clockMinutes(value) {
    const [hour, minute] = lessonClock(value).split(":").map(Number);
    return (hour || 0) * 60 + (minute || 0);
}

function lessonCard(slot, showTeacher) {
    return (_jsxs("div", { className: "rounded border border-blue-200 bg-blue-50 p-2 text-left text-xs", children: [
        _jsx("div", { className: "font-medium", children: slot.subject }),
        slot.className ? _jsx("div", { className: "text-gray-600", children: slot.className }) : null,
        showTeacher && slot.teacher ? _jsx("div", { className: "text-gray-600", children: slot.teacher }) : null,
        _jsx("div", { className: "text-gray-500", children: slot.end ? `${slot.start}–${slot.end}` : slot.start }),
        slot.swapped ? _jsx("div", { className: "mt-1 font-medium text-amber-800", children: "Swap" }) : null,
    ] }, slot.id));
}

function CalendarGrid({ lessons, showTeacher }) {
    const starts = [...new Set(lessons.map((slot) => slot.start).filter(Boolean))].sort((left, right) => clockMinutes(left) - clockMinutes(right));
    if (lessons.length === 0 || starts.length === 0) {
        return _jsx("p", { className: "text-sm text-gray-500", children: tx("attendance.no-timetable") });
    }
    return (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [
        _jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [
            _jsx("th", { className: "pb-2 text-left", children: tx("common.time") }),
            DAY_KEYS.slice(1).map((key, index) => _jsx("th", { className: "w-[12%] pb-2 text-center", children: tx(key) }, index + 1)),
        ] }) }),
        _jsx("tbody", { children: starts.map((start) => _jsxs("tr", { className: "border-b", children: [
            _jsx("td", { className: "py-2 pr-2 font-medium whitespace-nowrap", children: start }),
            [1, 2, 3, 4, 5, 6, 7].map((day) => {
                const cell = lessons.filter((slot) => slot.day === day && slot.start === start);
                return _jsx("td", { className: "h-24 px-1 py-2 align-top", children: cell.length
                    ? _jsx("div", { className: "space-y-1", children: cell.map((slot) => lessonCard(slot, showTeacher)) })
                    : _jsx("div", { className: "flex h-16 items-center justify-center rounded border border-dashed border-gray-200 text-xs text-gray-400", children: "-" }) }, day);
            }),
        ] }, start)) }),
    ] }) }));
}

function LessonTable({ lessons, showTeacher }) {
    const headings = [tx("common.day"), tx("common.time"), tx("common.class"), tx("common.subject")];
    if (showTeacher)
        headings.push(tx("common.teacher"));
    headings.push("Tag");
    const ordered = [...lessons].sort((left, right) => left.day - right.day || clockMinutes(left.start) - clockMinutes(right.start));
    return (_jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [
        _jsx("thead", { children: _jsxs("tr", { className: "border-b text-left", children: headings.map((heading) => _jsx("th", { className: "pb-2", children: heading }, heading)) }) }),
        _jsx("tbody", { children: ordered.length === 0
            ? _jsx("tr", { children: _jsx("td", { colSpan: headings.length, className: "py-4 text-gray-500", children: tx("attendance.no-timetable") }) })
            : ordered.map((slot) => _jsxs("tr", { className: "border-b", children: [
                _jsx("td", { className: "py-2", children: DAY_KEYS[slot.day] ? tx(DAY_KEYS[slot.day]) : slot.day }),
                _jsx("td", { className: "py-2", children: slot.end ? `${slot.start}–${slot.end}` : slot.start || "—" }),
                _jsx("td", { className: "py-2", children: slot.className || "—" }),
                _jsx("td", { className: "py-2", children: slot.subject }),
                showTeacher ? _jsx("td", { className: "py-2", children: slot.teacher || "—" }) : null,
                _jsx("td", { className: "py-2", children: slot.swapped ? _jsx("span", { className: "rounded bg-amber-100 px-2 py-1 text-xs font-medium text-amber-800", children: "Swap" }) : "—" }),
            ] }, slot.id)) }),
    ] }) }));
}

export function TimetableBoard({ slots, view, onViewChange, showTeacher = true }) {
    const lessons = (slots || []).map(normalizeSlot);
    return (_jsxs("div", { className: "space-y-4", children: [
        _jsxs("div", { className: "flex gap-2", children: [
            _jsx(Button, { type: "button", size: "sm", variant: view === "calendar" ? "default" : "outline", onClick: () => onViewChange("calendar"), children: tx("common.calendar") }),
            _jsx(Button, { type: "button", size: "sm", variant: view === "table" ? "default" : "outline", onClick: () => onViewChange("table"), children: tx("common.table") }),
        ] }),
        view === "table" ? _jsx(LessonTable, { lessons, showTeacher }) : _jsx(CalendarGrid, { lessons, showTeacher }),
    ] }));
}
