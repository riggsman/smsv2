import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import { api } from "@/lib/api/client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const DAYS = ["", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function TeacherSwaps({ academicYear }) {
    const [mine, setMine] = useState([]);
    const [targets, setTargets] = useState([]);
    const [swaps, setSwaps] = useState([]);
    const [entryId, setEntryId] = useState("");
    const [counterpartId, setCounterpartId] = useState("");
    const [phone, setPhone] = useState("");
    const [contractNumber, setContractNumber] = useState("");
    const [reason, setReason] = useState("");
    const [message, setMessage] = useState(null);
    const [error, setError] = useState(null);

    const load = async () => {
        const query = academicYear ? `?academic_year=${encodeURIComponent(academicYear)}` : "";
        const [slots, requests] = await Promise.all([
            api.get(`/timetable/slots${query}`),
            api.get("/timetable/swaps"),
        ]);
        setMine(slots || []);
        setSwaps(requests || []);
    };

    useEffect(() => {
        load().catch((caught) => setError(caught.message || "Unable to load your slots"));
    }, [academicYear]);

    const lookup = async () => {
        setError(null);
        const query = new URLSearchParams();
        if (phone.trim())
            query.set("phone", phone.trim());
        if (contractNumber.trim())
            query.set("contract_number", contractNumber.trim());
        if (academicYear)
            query.set("academic_year", academicYear);
        try {
            setTargets(await api.get(`/timetable/swap-targets?${query.toString()}`) || []);
        }
        catch (caught) {
            setTargets([]);
            setError(caught.message || "Teacher not found");
        }
    };

    const requestSwap = async (event) => {
        event.preventDefault();
        setError(null);
        setMessage(null);
        try {
            await api.post("/timetable/swaps", {
                entry_id: Number(entryId),
                counterpart_entry_id: Number(counterpartId),
                reason: reason.trim(),
            });
            setMessage("Swap request sent.");
            setReason("");
            await load();
        }
        catch (caught) {
            setError(caught.message || "Unable to request the swap");
        }
    };

    const decide = async (id, accept) => {
        setError(null);
        try {
            await api.post(`/timetable/swaps/${id}/${accept ? "accept" : "reject"}`);
            await load();
        }
        catch (caught) {
            setError(caught.message || "Unable to update the request");
        }
    };

    const label = (slot) => `${DAYS[slot.day] || slot.day} ${slot.start}–${slot.end} · ${slot.class_name} ${slot.stream_name} · ${slot.subject_name}`;

    return (_jsxs(Card, { children: [
        _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Swap a slot" }) }),
        _jsxs(CardContent, { className: "space-y-4", children: [
            error && _jsx("p", { className: "text-sm text-red-600", children: error }),
            message && _jsx("p", { className: "text-sm text-green-700", children: message }),
            _jsxs("form", { className: "grid gap-3 md:grid-cols-2", onSubmit: requestSwap, children: [
                _jsxs("div", { children: [
                    _jsx(Label, { children: "Your slot" }),
                    _jsxs("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: entryId, onChange: (event) => setEntryId(event.target.value), required: true, children: [
                        _jsx("option", { value: "", children: "Select" }),
                        mine.map((slot) => _jsx("option", { value: slot.id, children: label(slot) }, slot.id)),
                    ] }),
                ] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Other teacher phone" }), _jsx(Input, { value: phone, onChange: (event) => setPhone(event.target.value) })] }),
                _jsxs("div", { children: [_jsx(Label, { children: "Or contract number" }), _jsx(Input, { value: contractNumber, onChange: (event) => setContractNumber(event.target.value) })] }),
                _jsx("div", { className: "flex items-end", children: _jsx(Button, { type: "button", variant: "outline", onClick: lookup, children: "Find their slots" }) }),
                _jsxs("div", { className: "md:col-span-2", children: [
                    _jsx(Label, { children: "Their slot" }),
                    _jsxs("select", { className: "mt-1 w-full rounded-md border px-3 py-2", value: counterpartId, onChange: (event) => setCounterpartId(event.target.value), required: true, children: [
                        _jsx("option", { value: "", children: targets.length ? "Select" : "Look up a teacher first" }),
                        targets.map((slot) => _jsx("option", { value: slot.id, children: label(slot) }, slot.id)),
                    ] }),
                ] }),
                _jsxs("div", { className: "md:col-span-2", children: [_jsx(Label, { children: "Reason" }), _jsx(Input, { value: reason, onChange: (event) => setReason(event.target.value), required: true, minLength: 3 })] }),
                _jsx(Button, { type: "submit", children: "Request swap" }),
            ] }),
            _jsx("div", { children: swaps.filter((item) => item.status === "PENDING" && mine.some((slot) => slot.id === item.counterpart_entry_id)).map((item) => _jsxs("div", { className: "flex flex-wrap items-center gap-2 border-t py-2", children: [
                _jsxs("span", { className: "text-sm", children: ["Incoming request: ", item.reason] }),
                _jsx(Button, { type: "button", onClick: () => decide(item.id, true), children: "Accept" }),
                _jsx(Button, { type: "button", variant: "outline", onClick: () => decide(item.id, false), children: "Reject" }),
            ] }, item.id)) }),
        ] }),
    ] }));
}
