import { jsx as _jsx } from "react/jsx-runtime";
import { Suspense } from "react";
import { StudentsView } from "@/components/proprietor/students";
export default function ProprietorStudentsPage() {
    return (_jsx(Suspense, { fallback: null, children: _jsx(StudentsView, {}) }));
}
