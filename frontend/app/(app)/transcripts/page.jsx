import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { isUniversityInstitution, periodName, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
async function downloadPdf(path, filename) {
    const { useAuthStore } = await import("@/lib/store/auth");
    const token = useAuthStore.getState().accessToken;
    const res = await fetch(`${API_BASE}${path}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
        const body = await res.json().catch(() => null);
        const code = body?.error?.code || "DOWNLOAD_FAILED";
        const message = body?.error?.message || `Téléchargement impossible (${res.status})`;
        throw new ApiError(res.status, code, message, body?.error?.details ?? body?.detail);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
}
const formatMark = (value) => (value === null ? "-" : value.toFixed(2));
const formatDate = (value) => value ? new Date(`${value}T00:00:00`).toLocaleDateString("fr-FR") : "-";
const periodLabel = (university, term) => periodName(university, term);
export default function TranscriptsPage() {
    const authorization = useAuthStore((state) => state.authorization);
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const downloadsAllowed = authorization?.subscription?.allow_downloads !== false;
    const [students, setStudents] = useState([]);
    const [studentId, setStudentId] = useState(null);
    const [tab, setTab] = useState("transcript");
    const [transcript, setTranscript] = useState(null);
    const [slip, setSlip] = useState(null);
    const [academicYear, setAcademicYear] = useState("");
    const [term, setTerm] = useState(1);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    const [downloadsDisabled, setDownloadsDisabled] = useState(false);
    useEffect(() => {
        readInstitutionAcademicYear().then((year) => {
            if (year)
                setAcademicYear(year);
        });
        api
            .get("/admission/students")
            .then((res) => setStudents(res || []))
            .catch((e) => setError(e instanceof Error ? e.message : "Impossible de charger les élèves"));
    }, []);
    useEffect(() => {
        if (!studentId || tab !== "transcript")
            return;
        setLoading(true);
        setError(null);
        api
            .get(`/academics/transcripts/${studentId}`)
            .then(setTranscript)
            .catch((e) => {
            setTranscript(null);
            setError(e instanceof Error ? e.message : "Impossible de charger le relevé");
        })
            .finally(() => setLoading(false));
    }, [studentId, tab]);
    const generateSlip = async () => {
        setError(null);
        setSlip(null);
        if (!studentId) {
            setError("Choisissez un élève.");
            return;
        }
        if (!/^\d{4}-\d{4}$/.test(academicYear.trim())) {
            setError("L'année doit être au format YYYY-YYYY.");
            return;
        }
        setLoading(true);
        try {
            const res = await api.get(`/academics/result-slips/${studentId}?academic_year=${encodeURIComponent(academicYear.trim())}&term=${term}`);
            setSlip(res);
        }
        catch (e) {
            if (e instanceof ApiError && e.status === 409) {
                setError(e.message);
            }
            else {
                setError(e instanceof Error ? e.message : "Impossible de générer la fiche");
            }
        }
        finally {
            setLoading(false);
        }
    };
    const studentOptions = students.map((s) => ({ value: s.id, label: s.name }));
    const onDownload = (path, filename) => {
        setError(null);
        setDownloadsDisabled(false);
        if (!downloadsAllowed) {
            setDownloadsDisabled(true);
            setError("Téléchargements désactivés : votre abonnement a expiré. Réabonnez-vous ou changez de forfait pour les réactiver.");
            return;
        }
        downloadPdf(path, filename).catch((e) => {
            if (e instanceof ApiError && e.code === "TENANT_DOWNLOADS_DISABLED") {
                setDownloadsDisabled(true);
                setError(`Téléchargements désactivés : votre abonnement a expiré. Réabonnez-vous ou changez de forfait pour les réactiver.${e.message ? ` (${e.message})` : ""}`);
                return;
            }
            setError(e instanceof Error ? e.message : "Téléchargement impossible");
        });
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: "Relev\u00E9s et fiches de r\u00E9sultats" }), _jsx("p", { className: "text-sm text-gray-500", children: "Moyennes sur 20 par mati\u00E8re, calcul\u00E9es \u00E0 partir des notes saisies." })] }), error && (_jsx(Alert, { variant: "destructive", children: _jsxs(AlertDescription, { children: [error, downloadsDisabled && (_jsxs(_Fragment, { children: [" ", _jsx(Link, { href: "/subscription", className: "font-medium underline", children: "G\u00E9rer l'abonnement" })] }))] }) })), _jsx(Card, { children: _jsxs(CardContent, { className: "grid gap-4 pt-6 sm:grid-cols-2", children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { children: "\u00C9l\u00E8ve" }), _jsx(Select, { options: studentOptions, placeholder: "Choisir un \u00E9l\u00E8ve", isClearable: false, onChange: (option) => {
                                        setStudentId(option ? Number(option.value) : null);
                                        setSlip(null);
                                    } })] }), _jsxs("div", { className: "flex items-end gap-2", children: [_jsx(Button, { variant: tab === "transcript" ? "default" : "outline", onClick: () => setTab("transcript"), children: "Relev\u00E9" }), _jsx(Button, { variant: tab === "slip" ? "default" : "outline", onClick: () => setTab("slip"), children: "Fiche de r\u00E9sultats" })] })] }) }), tab === "transcript" && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs("div", { className: "flex items-center justify-between gap-3", children: [_jsx(CardTitle, { className: "text-base", children: transcript ? `Relevé - ${transcript.student_name}` : "Relevé" }), studentId && (_jsx(Button, { variant: "outline", size: "sm", onClick: () => onDownload(`/academics/transcripts/${studentId}/pdf`, `releve-${studentId}.pdf`), children: "T\u00E9l\u00E9charger PDF" }))] }) }), _jsxs(CardContent, { className: "space-y-6", children: [!studentId && _jsx("p", { className: "text-sm text-gray-500", children: "Choisissez un \u00E9l\u00E8ve pour afficher son relev\u00E9." }), loading && _jsx("p", { className: "text-sm text-gray-500", children: "Chargement..." }), transcript && transcript.years.length === 0 && (_jsx("p", { className: "text-sm text-gray-500", children: "Aucune note enregistr\u00E9e pour cet \u00E9l\u00E8ve." })), transcript?.years.map((year) => (_jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex items-center gap-3", children: [_jsx("h2", { className: "text-lg font-semibold", children: year.academic_year }), _jsxs(Badge, { variant: "outline", children: ["Moyenne annuelle : ", formatMark(year.average), " / 20"] }), year.calendar_source === "NONE" && (_jsx(Badge, { variant: "secondary", children: "Calendrier non configur\u00E9" }))] }), year.periods.map((period) => (_jsxs("div", { className: "rounded-md border p-3", children: [_jsxs("div", { className: "mb-2 flex flex-wrap items-center gap-3 text-sm", children: [_jsx("span", { className: "font-medium", children: periodLabel(university, period.term) }), _jsxs("span", { className: "text-gray-500", children: [formatDate(period.period_start_date), " - ", formatDate(period.period_end_date)] }), _jsxs("span", { children: ["Moyenne : ", formatMark(period.average), " / 20"] })] }), _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "py-1 text-left", children: "Mati\u00E8re" }), _jsx("th", { className: "py-1 text-right", children: "Moyenne /20" }), _jsx("th", { className: "py-1 text-right", children: "\u00C9valuations" })] }) }), _jsx("tbody", { children: period.subjects.map((subject) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsx("td", { className: "py-1", children: subject.subject_name }), _jsx("td", { className: "py-1 text-right", children: formatMark(subject.average) }), _jsx("td", { className: "py-1 text-right", children: subject.assessments_count })] }, subject.subject_id))) })] })] }, period.term)))] }, year.academic_year)))] })] })), tab === "slip" && (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: "Fiche de r\u00E9sultats" }) }), _jsxs(CardContent, { className: "space-y-6", children: [_jsxs("div", { className: "grid gap-4 sm:grid-cols-3", children: [_jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "slip-year", children: "Ann\u00E9e scolaire" }), _jsx(Input, { id: "slip-year", value: academicYear, onChange: (event) => setAcademicYear(event.target.value), placeholder: "2026-2027", maxLength: 20 })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "slip-term", children: university ? "Semester" : "Term" }), _jsx("select", { id: "slip-term", value: term, onChange: (event) => setTerm(Number(event.target.value)), className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: periodNumbers(university).map((value) => (_jsx("option", { value: value, children: periodName(university, value) }, value))) })] }), _jsx("div", { className: "flex items-end", children: _jsx(Button, { onClick: generateSlip, disabled: loading || !studentId, className: "w-full", children: "G\u00E9n\u00E9rer la fiche" }) })] }), _jsxs("p", { className: "text-xs text-gray-500", children: [university
                                        ? "Les universités utilisent les semestres 1 et 2."
                                        : "Les trimestres 1, 2 et 3 s'appliquent. Les semestres sont réservés aux universités.", " ", "Un calendrier acad\u00E9mique doit \u00EAtre configur\u00E9 pour l'ann\u00E9e."] }), slip && (_jsxs("div", { className: "space-y-3", children: [_jsxs("div", { className: "flex flex-wrap items-center gap-3 text-sm", children: [_jsx("span", { className: "font-semibold", children: slip.student_name }), _jsx("span", { children: slip.academic_year }), _jsx("span", { children: periodLabel(university, slip.term) }), _jsxs("span", { className: "text-gray-500", children: [formatDate(slip.period_start_date), " - ", formatDate(slip.period_end_date)] }), _jsxs(Badge, { variant: "outline", children: ["Moyenne : ", formatMark(slip.average), " / 20"] }), slip.class_rank !== null && (_jsxs(Badge, { variant: "outline", children: ["Rang : ", slip.class_rank, " / ", slip.total_students] })), slip.remark && (_jsxs(Badge, { variant: "secondary", children: [slip.remark.grade, " - ", slip.remark.mention_fr || slip.remark.mention_en] })), _jsx(Button, { variant: "outline", size: "sm", onClick: () => onDownload(`/academics/result-slips/${slip.student_id}/pdf?academic_year=${encodeURIComponent(slip.academic_year)}&term=${slip.term}`, `fiche-${slip.student_id}-${slip.academic_year}-${slip.term}.pdf`), children: "T\u00E9l\u00E9charger PDF" })] }), slip.remark && (_jsxs("p", { className: "text-sm text-gray-700", children: [slip.remark.remark_fr || slip.remark.remark_en, slip.remark.remark_en && slip.remark.remark_fr ? ` / ${slip.remark.remark_en}` : ""] })), _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "py-1 text-left", children: "Mati\u00E8re" }), _jsx("th", { className: "py-1 text-right", children: "Moyenne /20" }), _jsx("th", { className: "py-1 text-right", children: "\u00C9valuations" })] }) }), _jsx("tbody", { children: slip.subjects.map((subject) => (_jsxs("tr", { className: "border-b last:border-0", children: [_jsx("td", { className: "py-1", children: subject.subject_name }), _jsx("td", { className: "py-1 text-right", children: formatMark(subject.average) }), _jsx("td", { className: "py-1 text-right", children: subject.assessments_count })] }, subject.subject_id))) })] })] }))] })] }))] }));
}
