import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DAYS = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const EMPTY = {
    day: "1",
    start_time: "07:00",
    end_time: "08:00",
    class_id: "",
    stream_id: "",
    subject_id: "",
    teacher_id: "",
};
const selectClass = "mt-1 flex h-10 w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm";

export default function PlatformTimetablePage() {
    const params = useParams();
    const schoolId = params.id;
    const [year, setYear] = useState("");
    const [ready, setReady] = useState(false);
    const [options, setOptions] = useState({ classes: [], streams: [], subjects: [], teachers: [] });
    const [slots, setSlots] = useState([]);
    const [form, setForm] = useState(EMPTY);
    const [editingId, setEditingId] = useState(null);
    const [error, setError] = useState(null);
    const [busy, setBusy] = useState(false);

    const loadSlots = async (academicYear) => {
        const query = new URLSearchParams();
        if (academicYear.trim())
            query.set("academic_year", academicYear.trim());
        const rows = await api.get(`/platform/institutions/${schoolId}/timetable?${query.toString()}`);
        setSlots(rows || []);
    };

    useEffect(() => {
        setReady(false);
        api.get(`/platform/institutions/${schoolId}/timetable/options`)
            .then((payload) => {
            setOptions(payload || EMPTY);
            if (payload?.academic_year)
                setYear(payload.academic_year);
            setReady(true);
        })
            .catch((caught) => {
            setError(caught.message || "Unable to load timetable choices");
            setReady(true);
        });
    }, [schoolId]);

    useEffect(() => {
        if (!ready)
            return;
        loadSlots(year).catch((caught) => setError(caught.message || "Unable to load the timetable"));
    }, [schoolId, year, ready]);

    const setField = (key, value) => setForm((current) => ({ ...current, [key]: value }));

    const edit = (slot) => {
        setEditingId(slot.id);
        setYear(slot.academic_year);
        setForm({
            day: String(slot.day),
            start_time: slot.start,
            end_time: slot.end,
            class_id: String(slot.class_id),
            stream_id: String(slot.stream_id),
            subject_id: String(slot.subject_id),
            teacher_id: String(slot.teacher_id),
        });
        setError(null);
    };

    const reset = () => {
        setEditingId(null);
        setForm(EMPTY);
    };

    const save = async (event) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        const body = {
            academic_year: year.trim(),
            day: Number(form.day),
            start_time: form.start_time.slice(0, 5),
            end_time: form.end_time.slice(0, 5),
            class_id: Number(form.class_id),
            stream_id: Number(form.stream_id),
            subject_id: Number(form.subject_id),
            teacher_id: Number(form.teacher_id),
        };
        try {
            if (editingId)
                await api.patch(`/platform/institutions/${schoolId}/timetable/${editingId}`, body);
            else
                await api.post(`/platform/institutions/${schoolId}/timetable`, body);
            reset();
            await loadSlots(year);
        }
        catch (caught) {
            setError(caught.message || "Unable to save this lesson");
        }
        finally {
            setBusy(false);
        }
    };

    const choices = (items, label) => [
        _jsx("option", { value: "", children: label }, "empty"),
        ...(items || []).map((item) => _jsx("option", { value: item.id, children: item.name }, item.id)),
    ];

    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx(Link, { href: `/platform/schools/${schoolId}`, className: "text-sm text-blue-600 hover:text-blue-500", children: "Back to institution" }),
            _jsx("h1", { className: "mt-2 text-2xl font-bold", children: "Institution timetable" }),
            _jsx("p", { className: "text-gray-600", children: "Create a lesson or update one that is already on the timetable." }),
        ] }),
        error ? _jsx("p", { className: "text-sm text-red-600", children: error }) : null,
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: editingId ? "Update lesson" : "New lesson" }) }),
            _jsxs("form", { onSubmit: save, children: _jsxs(CardContent, { className: "grid gap-4 md:grid-cols-3", children: [
                _jsxs("div", { children: [_jsx(Label, { children: "Academic year" }), _jsx(Input, { value: year, onChange: (event) => setYear(event.target.value), required: true })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Day" }), _jsx("select", { className: selectClass, value: form.day, onChange: (event) => setField("day", event.target.value), children: [1, 2, 3, 4, 5, 6, 7].map((day) => _jsx("option", { value: day, children: DAYS[day] }, day)) })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Start" }), _jsx(Input, { type: "time", value: form.start_time, onChange: (event) => setField("start_time", event.target.value), required: true })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "End" }), _jsx(Input, { type: "time", value: form.end_time, onChange: (event) => setField("end_time", event.target.value), required: true })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Class" }), _jsx("select", { className: selectClass, value: form.class_id, onChange: (event) => setField("class_id", event.target.value), required: true, children: choices(options.classes, "Select class") })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Stream" }), _jsx("select", { className: selectClass, value: form.stream_id, onChange: (event) => setField("stream_id", event.target.value), required: true, children: choices(options.streams, "Select stream") })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Subject" }), _jsx("select", { className: selectClass, value: form.subject_id, onChange: (event) => setField("subject_id", event.target.value), required: true, children: choices(options.subjects, "Select subject") })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Teacher" }), _jsx("select", { className: selectClass, value: form.teacher_id, onChange: (event) => setField("teacher_id", event.target.value), required: true, children: choices(options.teachers, "Select teacher") })] }),
                _jsxs("div", { className: "flex items-end gap-2 md:col-span-3", children: [
                    _jsx(Button, { type: "submit", disabled: busy, children: busy ? "Saving…" : editingId ? "Update lesson" : "Create lesson" }),
                    editingId ? _jsx(Button, { type: "button", variant: "outline", onClick: reset, children: "Cancel" }) : null,
                ] }),
            ] }) }),
        ] }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Lessons" }) }),
            _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [
                _jsx("thead", { children: _jsxs("tr", { className: "border-b text-left", children: ["Day", "Time", "Class", "Subject", "Teacher", ""].map((heading) => _jsx("th", { className: "pb-2", children: heading }, heading || "action")) }) }),
                _jsx("tbody", { children: slots.length === 0
                    ? _jsx("tr", { children: _jsx("td", { colSpan: 6, className: "py-4 text-gray-500", children: "No lessons for this year." }) })
                    : slots.map((slot) => _jsxs("tr", { className: "border-b", children: [
                        _jsx("td", { className: "py-2", children: DAYS[slot.day] || slot.day }),
                        _jsx("td", { className: "py-2", children: `${slot.start}–${slot.end}` }),
                        _jsx("td", { className: "py-2", children: `${slot.class_name} ${slot.stream_name}` }),
                        _jsx("td", { className: "py-2", children: slot.subject_name }),
                        _jsx("td", { className: "py-2", children: slot.teacher_name }),
                        _jsx("td", { className: "py-2 text-right", children: _jsx(Button, { type: "button", variant: "outline", onClick: () => edit(slot), children: "Edit" }) }),
                    ] }, slot.id)) }),
            ] }) }),
        ] }),
    ] }));
}
