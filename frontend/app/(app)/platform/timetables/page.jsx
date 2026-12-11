import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function PlatformTimetablesPage() {
    const [institutions, setInstitutions] = useState([]);
    const [error, setError] = useState(null);
    useEffect(() => {
        api.get("/platform/institutions")
            .then((rows) => setInstitutions(rows || []))
            .catch((caught) => setError(caught.message || "Unable to load institutions"));
    }, []);
    return (_jsxs("div", { className: "space-y-6", children: [
        _jsxs("div", { children: [
            _jsx("h1", { className: "text-2xl font-bold", children: "Timetables" }),
            _jsx("p", { className: "text-gray-600", children: "Choose an institution to create or update its lessons." }),
        ] }),
        error ? _jsx("p", { className: "text-sm text-red-600", children: error }) : null,
        _jsxs(Card, { children: [
            _jsx(CardHeader, { children: _jsx(CardTitle, { children: "Institutions" }) }),
            _jsx(CardContent, { children: institutions.length === 0
                ? _jsx("p", { className: "text-sm text-gray-500", children: "No institutions yet." })
                : _jsx("ul", { className: "divide-y", children: institutions.map((institution) => _jsxs("li", { className: "flex items-center justify-between py-3", children: [
                    _jsxs("div", { children: [
                        _jsx("div", { className: "font-medium", children: institution.name }),
                        _jsx("div", { className: "text-sm text-gray-500", children: institution.status }),
                    ] }),
                    _jsx(Link, { href: `/platform/schools/${institution.id}/timetable`, className: "text-sm font-medium text-blue-600 hover:text-blue-500", children: "Open timetable" }),
                ] }, institution.id)) }) }),
        ] }),
    ] }));
}
