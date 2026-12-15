import { useEffect, useMemo, useState } from "react";
import { FileBadge, FileText, GraduationCap, Mail, Users } from "lucide-react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { isUniversityInstitution, periodName, periodNumbers } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { downloadsDisabledMessage, isDownloadBlocked, useDownloadsAllowed } from "@/lib/downloads";
import { useI18n } from "@/components/providers/i18n-provider";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import Select from "@/components/ui/react-select";

const ISSUERS = ["SUPER_ADMIN", "SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL"];
const KINDS = [
    { value: "ACHIEVEMENT", label: "Achievement / Excellence" },
    { value: "ENROLLMENT", label: "Enrollment / Attendance" },
    { value: "COMPLETION", label: "Completion / Graduation" },
    { value: "CONDUCT", label: "Good conduct" },
];

function slug(text) {
    return (text || "document").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "document";
}

/**
 * Generate school documents on demand. Each file is built by the server when
 * requested and streamed straight to the browser; nothing is stored.
 */
export default function DocumentsPage() {
    const { tr } = useI18n();
    const user = useAuthStore((state) => state.user);
    const university = isUniversityInstitution(user?.institutionTypeCode);
    const canIssue = ISSUERS.includes(user?.role);
    const downloadsAllowed = useDownloadsAllowed();

    const [students, setStudents] = useState([]);
    const [classes, setClasses] = useState([]);
    const [student, setStudent] = useState(null);
    const [klass, setKlass] = useState(null);
    const [academicYear, setAcademicYear] = useState("");
    const [term, setTerm] = useState(1);
    const [busy, setBusy] = useState(null);
    const [error, setError] = useState(null);
    const [letter, setLetter] = useState({ deadline: "", department: "", faculty: "", program: "" });
    const [certificate, setCertificate] = useState({ kind: "ACHIEVEMENT", title: "", text: "", issued_on: "", signer_name: "" });

    useEffect(() => {
        readInstitutionAcademicYear().then((year) => year && setAcademicYear(year)).catch(() => undefined);
        api.get("/admission/students").then((rows) => setStudents(rows || [])).catch((e) => setError(e.message));
        api.get("/academic/classes").then((rows) => setClasses(rows || [])).catch(() => undefined);
    }, []);

    const studentOptions = useMemo(() => students.map((s) => ({ value: s.id, label: s.name })), [students]);
    const classOptions = useMemo(() => classes.map((c) => ({ value: c.id, label: c.name })), [classes]);
    const periodOptions = periodNumbers(university).map((n) => ({ value: n, label: tr(periodName(university, n)) }));

    const run = async (key, action) => {
        setBusy(key);
        setError(null);
        try {
            await action();
        }
        catch (e) {
            setError(isDownloadBlocked(e) ? downloadsDisabledMessage() : e.message || tr("The document could not be generated"));
        }
        finally {
            setBusy(null);
        }
    };

    const name = slug(student?.label);
    const yearQuery = `academic_year=${encodeURIComponent(academicYear.trim())}&term=${term}`;

    const admissionLetter = () => run("letter", () => {
        const params = new URLSearchParams();
        Object.entries(letter).forEach(([key, value]) => value && params.set(key, value));
        if (academicYear.trim())
            params.set("academic_year", academicYear.trim());
        return api.download(`/documents/admission-letters/${student.value}?${params}`, `admission-letter-${name}.pdf`);
    });
    const certificateFile = () => run("certificate", () => api.downloadPost("/documents/certificates", {
        student_id: student.value,
        kind: certificate.kind,
        academic_year: academicYear.trim() || undefined,
        title: certificate.title || undefined,
        text: certificate.text || undefined,
        issued_on: certificate.issued_on || undefined,
        signer_name: certificate.signer_name || undefined,
    }, `certificate-${certificate.kind.toLowerCase()}-${name}.pdf`));
    const reportCard = () => run("report", () => api.download(`/documents/report-cards/${student.value}?${yearQuery}`, `report-card-${name}-${academicYear}-${term}.pdf`));
    const classReportCards = () => run("class", () => api.download(`/documents/report-cards/class/${klass.value}?${yearQuery}`, `report-cards-${slug(klass.label)}-${academicYear}-${term}.pdf`));
    const transcript = () => run("transcript", () => api.download(`/documents/transcripts/${student.value}`, `transcript-${name}.pdf`));

    const needsYear = !academicYear.trim();

    return (
        <div className="space-y-6">
            <div>
                <h1 className="text-2xl font-bold">{tr("Documents")}</h1>
                <p className="text-gray-600">{tr("Generate admission letters, certificates, report cards and transcripts. Files are created when you ask for them and are not stored.")}</p>
            </div>
            {!downloadsAllowed && (<Alert variant="destructive"><AlertDescription>{downloadsDisabledMessage()}</AlertDescription></Alert>)}
            {error && (<Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>)}

            <Card>
                <CardHeader><CardTitle className="text-base">{tr("Student and period")}</CardTitle></CardHeader>
                <CardContent className="grid gap-4 md:grid-cols-3">
                    <div className="md:col-span-1">
                        <Label>{tr("Student")}</Label>
                        <Select options={studentOptions} value={student} onChange={setStudent} placeholder={tr("Search a student")} isClearable />
                    </div>
                    <div>
                        <Label htmlFor="doc-year">{tr("Academic year")}</Label>
                        <Input id="doc-year" value={academicYear} onChange={(e) => setAcademicYear(e.target.value)} placeholder="2026-2027" />
                    </div>
                    <div>
                        <Label>{university ? tr("Semester") : tr("Term")}</Label>
                        <Select options={periodOptions} value={periodOptions.find((o) => o.value === term)} onChange={(o) => setTerm(o?.value || 1)} />
                    </div>
                </CardContent>
            </Card>

            <div className="grid gap-6 lg:grid-cols-2">
                <Card>
                    <CardHeader><CardTitle className="flex items-center gap-2 text-base"><FileText className="h-4 w-4" />{tr("Report card and transcript")}</CardTitle></CardHeader>
                    <CardContent className="flex flex-wrap gap-2">
                        <Button disabled={!downloadsAllowed || !student || needsYear || busy} onClick={reportCard}>{busy === "report" ? tr("Generating...") : tr("Report card")}</Button>
                        <Button variant="outline" disabled={!downloadsAllowed || !student || busy} onClick={transcript}>{busy === "transcript" ? tr("Generating...") : tr("Transcript")}</Button>
                    </CardContent>
                </Card>

                <Card>
                    <CardHeader><CardTitle className="flex items-center gap-2 text-base"><Users className="h-4 w-4" />{tr("Report cards for a whole class")}</CardTitle></CardHeader>
                    <CardContent className="space-y-3">
                        <Select options={classOptions} value={klass} onChange={setKlass} placeholder={tr("Choose a class")} isClearable />
                        <Button disabled={!downloadsAllowed || !klass || needsYear || busy} onClick={classReportCards}>{busy === "class" ? tr("Generating...") : tr("Download class report cards")}</Button>
                    </CardContent>
                </Card>

                {canIssue && (
                    <Card>
                        <CardHeader><CardTitle className="flex items-center gap-2 text-base"><Mail className="h-4 w-4" />{tr("Admission letter")}</CardTitle></CardHeader>
                        <CardContent className="space-y-3">
                            <div>
                                <Label htmlFor="letter-deadline">{tr("Acceptance deadline (optional)")}</Label>
                                <Input id="letter-deadline" type="date" value={letter.deadline} onChange={(e) => setLetter({ ...letter, deadline: e.target.value })} />
                            </div>
                            {university && (
                                <div className="grid gap-3 sm:grid-cols-3">
                                    <Input placeholder={tr("Department")} value={letter.department} onChange={(e) => setLetter({ ...letter, department: e.target.value })} />
                                    <Input placeholder={tr("Faculty / School")} value={letter.faculty} onChange={(e) => setLetter({ ...letter, faculty: e.target.value })} />
                                    <Input placeholder={tr("Program")} value={letter.program} onChange={(e) => setLetter({ ...letter, program: e.target.value })} />
                                </div>
                            )}
                            <Button disabled={!downloadsAllowed || !student || busy} onClick={admissionLetter}>{busy === "letter" ? tr("Generating...") : tr("Download admission letter")}</Button>
                        </CardContent>
                    </Card>
                )}

                {canIssue && (
                    <Card>
                        <CardHeader><CardTitle className="flex items-center gap-2 text-base"><FileBadge className="h-4 w-4" />{tr("Certificate")}</CardTitle></CardHeader>
                        <CardContent className="space-y-3">
                            <div className="grid gap-3 sm:grid-cols-2">
                                <div>
                                    <Label>{tr("Certificate type")}</Label>
                                    <Select
                                        options={KINDS.map((k) => ({ value: k.value, label: tr(k.label) }))}
                                        value={{ value: certificate.kind, label: tr(KINDS.find((k) => k.value === certificate.kind).label) }}
                                        onChange={(o) => setCertificate({ ...certificate, kind: o?.value || "ACHIEVEMENT" })}
                                    />
                                </div>
                                <div>
                                    <Label htmlFor="cert-date">{tr("Date issued")}</Label>
                                    <Input id="cert-date" type="date" value={certificate.issued_on} onChange={(e) => setCertificate({ ...certificate, issued_on: e.target.value })} />
                                </div>
                            </div>
                            <Input placeholder={tr("Signed by (optional, defaults to the principal)")} maxLength={80} value={certificate.signer_name} onChange={(e) => setCertificate({ ...certificate, signer_name: e.target.value })} />
                            <textarea
                                className="min-h-[72px] w-full rounded-md border border-input px-3 py-2 text-sm"
                                maxLength={400}
                                placeholder={tr("Citation (optional, a standard text is used otherwise)")}
                                value={certificate.text}
                                onChange={(e) => setCertificate({ ...certificate, text: e.target.value })}
                            />
                            <Button disabled={!downloadsAllowed || !student || busy} onClick={certificateFile}>{busy === "certificate" ? tr("Generating...") : tr("Download certificate")}</Button>
                        </CardContent>
                    </Card>
                )}
            </div>
            <p className="flex items-center gap-2 text-xs text-gray-500"><GraduationCap className="h-4 w-4" />{tr("Every document carries a QR code that anyone can scan to confirm it was issued by this institution.")}</p>
        </div>
    );
}
