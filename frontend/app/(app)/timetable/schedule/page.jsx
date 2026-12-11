import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DAYS = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export default function TimetableSchedulePage() {
    const user = useAuthStore((state) => state.user);
    const canAllocate = user?.role === "SCHOOL_ADMIN" || user?.role === "INSTITUTION_ADMIN";
    const [year, setYear] = useState("");
    const [yearReady, setYearReady] = useState(false);
    const [teacherId, setTeacherId] = useState("");
    const [teachers, setTeachers] = useState([]);
    const [classes, setClasses] = useState([]);
    const [streams, setStreams] = useState([]);
    const [subjects, setSubjects] = useState([]);
    const [slots, setSlots] = useState([]);
    const [notices, setNotices] = useState([]);
    const [error, setError] = useState(null);
    const [busy, setBusy] = useState(false);
    const [form, setForm] = useState({
        day: "1",
        start_time: "07:00",
        end_time: "08:00",
        class_id: "",
        stream_id: "",
        subject_id: "",
        phone: "",
        contract_number: "",
    });

    const load = async () => {
        setError(null);
        const query = new URLSearchParams();
        if (year.trim())
            query.set("academic_year", year.trim());
        if (teacherId)
            query.set("teacher_id", teacherId);
        try {
            const [slotRows, noticeRows] = await Promise.all([
                api.get(`/timetable/slots?${query.toString()}`),
                api.get("/timetable/notifications"),
            ]);
            setSlots(slotRows || []);
            setNotices(noticeRows || []);
        }
        catch (caught) {
            setError(caught.message || "Unable to load the timetable");
        }
    };

    useEffect(() => {
        api.get("/academic/classes").then((rows) => setClasses(rows || [])).catch(() => setClasses([]));
        api.get("/academic/streams").then((rows) => setStreams(rows || [])).catch(() => setStreams([]));
        api.get("/academic/subjects").then((rows) => setSubjects(rows || [])).catch(() => setSubjects([]));
        api.get("/teachers?limit=1000").then((rows) => setTeachers(rows || [])).catch(() => setTeachers([]));
        readInstitutionAcademicYear().then((value) => {
            if (value)
                setYear(value);
            setYearReady(true);
        });
    }, []);

    useEffect(() => {
        if (yearReady)
            load();
    }, [year, teacherId, yearReady]);

    const setField = (key, value) => setForm((current) => ({ ...current, [key]: value }));

    const allocate = async (event) => {
        event.preventDefault();
        setBusy(true);
        setError(null);
        try {
            await api.post("/timetable/slots", {
                academic_year: year.trim(),
                day: Number(form.day),
                start_time: form.start_time,
                end_time: form.end_time,
                class_id: Number(form.class_id),
                stream_id: Number(form.stream_id),
                subject_id: Number(form.subject_id),
                phone: form.phone.trim() || null,
                contract_number: form.contract_number.trim() || null,
            });
            await load();
        }
        catch (caught) {
            setError(caught.message || "Unable to allocate this slot");
        }
        finally {
            setBusy(false);
        }
    };

    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: "Timetable schedule" }),
            _jsx("p", { className: "text-gray-600", children: canAllocate
                ? "Allocate one lesson at a time. A class and a teacher can each hold only one lesson at the same time."
                : "View every teacher, or one teacher. Slots exchanged by teachers are tagged." }),
        ] }),
        error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Filters" }) }),
            _jsxs(CardContent, { className: "grid gap-4 md:grid-cols-3", children: [
                _jsxs("div", { children: [_jsx(Label, { children: "Academic year" }), _jsx(Input, { value: year, onChange: (event) => setYear(event.target.value) })] }),
                _jsxs("div", { children: [
                    _jsx(Label, { children: "Teacher" }),
                    _jsxs("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: teacherId, onChange: (event) => setTeacherId(event.target.value), children: [
                        _jsx("option", { value: "", children: "All teachers" }),
                        teachers.map((teacher) => _jsx("option", { value: teacher.id, children: teacher.name || `Teacher ${teacher.id}` }, teacher.id)),
                    ] }),
                ] }),
            ] }),
        ] }),
        canAllocate ? _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Allocate a slot" }) }),
            _jsxs("form", { onSubmit: allocate, children: _jsxs(CardContent, { className: "grid gap-4 md:grid-cols-3", children: [
                _jsxs("div", { children: [_jsx(Label, { children: "Day" }), _jsx("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: form.day, onChange: (event) => setField("day", event.target.value), children: [1, 2, 3, 4, 5, 6, 7].map((day) => _jsx("option", { value: day, children: DAYS[day] }, day)) })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Start" }), _jsx(Input, { type: "time", value: form.start_time, onChange: (event) => setField("start_time", event.target.value), required: true })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "End" }), _jsx(Input, { type: "time", value: form.end_time, onChange: (event) => setField("end_time", event.target.value), required: true })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Class" }), _jsx("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: form.class_id, onChange: (event) => setField("class_id", event.target.value), required: true, children: [_jsx("option", { value: "", children: "Select" }), classes.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Stream" }), _jsx("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: form.stream_id, onChange: (event) => setField("stream_id", event.target.value), required: true, children: [_jsx("option", { value: "", children: "Select" }), streams.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Subject" }), _jsx("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: form.subject_id, onChange: (event) => setField("subject_id", event.target.value), required: true, children: [_jsx("option", { value: "", children: "Select" }), subjects.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Teacher phone" }), _jsx(Input, { value: form.phone, onChange: (event) => setField("phone", event.target.value), placeholder: "Optional if contract is set" })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Contract number" }), _jsx(Input, { value: form.contract_number, onChange: (event) => setField("contract_number", event.target.value), placeholder: "Optional if phone is set" })] }),
                _jsx("div", { className: "md:col-span-3", children: _jsx(Button, { type: "submit", disabled: busy, children: busy ? "Saving…" : "Allocate slot" }) }),
            ] }) }),
        ] }) : null,
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Lessons" }) }),
            _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [
                _jsx("thead", { children: _jsxs("tr", { className: "border-b text-left", children: ["Day", "Time", "Class", "Subject", "Teacher", "Tag"].map((heading) => _jsx("th", { className: "pb-2", children: heading }, heading)) }) }),
                _jsx("tbody", { children: slots.length === 0
                    ? _jsx("tr", { children: _jsx("td", { colSpan: 6, className: "py-4 text-gray-500", children: "No slots for this view." }) })
                    : slots.map((slot) => _jsxs("tr", { className: "border-b", children: [
                        _jsx("td", { className: "py-2", children: DAYS[slot.day] || slot.day }),
                        _jsx("td", { className: "py-2", children: `${slot.start}–${slot.end}` }),
                        _jsx("td", { className: "py-2", children: `${slot.class_name} ${slot.stream_name}` }),
                        _jsx("td", { className: "py-2", children: slot.subject_name }),
                        _jsx("td", { className: "py-2", children: slot.teacher_name }),
                        _jsx("td", { className: "py-2", children: slot.swapped ? _jsx("span", { className: "rounded bg-amber-100 px-2 py-1 text-xs font-medium text-amber-800", children: "Swap" }) : "—" }),
                    ] }, slot.id)) }),
            ] }) }),
        ] }),
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "In-app notices" }) }),
            _jsx(CardContent, { children: notices.length === 0
                ? _jsx("p", { className: "text-sm text-gray-500", children: "No timetable notices." })
                : notices.map((notice) => _jsxs("div", { className: "border-b py-2", children: [
                    _jsx("b", { children: notice.title }),
                    _jsx("p", { className: "text-sm text-gray-600", children: notice.body }),
                ] }, notice.id)) }),
        ] }),
    ] }));
}
