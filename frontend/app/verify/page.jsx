import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { api, apiUrl } from "@/lib/api/client";
import { useBranding } from "@/lib/branding";
import { useI18n } from "@/components/providers/i18n-provider";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const TYPE_LABELS = {
    ADMISSION_LETTER: "Admission letter",
    CERTIFICATE: "Certificate",
    REPORT_CARD: "Report card",
    TRANSCRIPT: "Transcript",
    INVOICE: "Invoice",
    RECEIPT: "Receipt",
};

function money(cents) {
    if (cents == null)
        return "—";
    return `${Math.round(cents / 100).toLocaleString("fr-FR")} XAF`;
}

function Row({ label, value }) {
    if (value == null || value === "")
        return null;
    return (
        <div className="flex justify-between gap-4 border-b border-gray-100 py-2 text-sm last:border-0">
            <dt className="text-gray-500">{label}</dt>
            <dd className="text-right font-medium text-gray-900">{value}</dd>
        </div>
    );
}

/**
 * Public page opened by the QR code printed on documents:
 * /{tenantCode}/verify/{token}. No sign-in needed.
 */
export default function VerifyDocumentPage() {
    const { tr } = useI18n();
    const { tenantCode, token } = useParams();
    const { logoUrl } = useBranding();
    const [state, setState] = useState({ loading: true, result: null, error: null });

    useEffect(() => {
        let active = true;
        api.get(`/documents/${encodeURIComponent(tenantCode)}/verify/${encodeURIComponent(token)}`)
            .then((result) => active && setState({ loading: false, result, error: null }))
            .catch((e) => active && setState({ loading: false, result: null, error: e.message }));
        return () => {
            active = false;
        };
    }, [tenantCode, token]);

    const { loading, result, error } = state;
    const valid = result?.valid === true;
    const facts = result || {};
    const shownLogo = apiUrl(facts.institution?.logo_url) || logoUrl;

    return (
        <div className="flex min-h-screen items-center justify-center bg-gray-50 px-4 py-10">
            <Card className="w-full max-w-lg">
                <CardHeader className="items-center text-center">
                    {shownLogo && <img src={shownLogo} alt="" className="mb-2 h-14 w-14 object-contain" />}
                    <CardTitle className="text-xl">{tr("Document verification")}</CardTitle>
                    <p className="text-sm text-gray-500">{tr("Institution code")}: {tenantCode}</p>
                </CardHeader>
                <CardContent className="space-y-4">
                    {loading && (<p className="flex items-center justify-center gap-2 text-sm text-gray-500"><Loader2 className="h-4 w-4 animate-spin" />{tr("Checking...")}</p>)}
                    {!loading && (error || !valid) && (
                        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-center">
                            <XCircle className="mx-auto h-10 w-10 text-red-600" />
                            <p className="mt-2 font-semibold text-red-800">{tr("This document could not be verified")}</p>
                            <p className="mt-1 text-sm text-red-700">{tr("It was not issued by this institution through the platform, or the record no longer exists. Treat it as invalid.")}</p>
                        </div>
                    )}
                    {!loading && valid && (
                        <>
                            <div className="rounded-lg border border-green-200 bg-green-50 p-4 text-center">
                                <CheckCircle2 className="mx-auto h-10 w-10 text-green-600" />
                                <p className="mt-2 font-semibold text-green-800">{tr("Authentic document")}</p>
                                <p className="mt-1 text-sm text-green-700">{tr("Issued by {0} through the platform.").replace("{0}", facts.institution?.name || "")}</p>
                            </div>
                            <dl>
                                <Row label={tr("Document")} value={tr(TYPE_LABELS[facts.document_type] || facts.document_type)} />
                                <Row label={tr("Institution")} value={[facts.institution?.name, facts.institution?.city].filter(Boolean).join(", ")} />
                                <Row label={tr("Issued on")} value={facts.issued_on} />
                                <Row label={tr("Student")} value={facts.student?.name} />
                                <Row label={tr("Student status")} value={facts.student?.status} />
                                <Row label={tr("Certificate No.")} value={facts.certificate?.number} />
                                <Row label={tr("Academic year")} value={facts.certificate?.academic_year || facts.report_card?.academic_year || facts.invoice?.academic_year} />
                                <Row label={tr("Period")} value={facts.report_card?.term} />
                                <Row label={tr("Average /20")} value={facts.report_card?.average != null ? facts.report_card.average.toFixed(2) : null} />
                                <Row label={tr("Receipt No.")} value={facts.receipt?.number} />
                                <Row label={tr("Amount")} value={facts.receipt ? money(facts.receipt.amount) : facts.invoice ? money(facts.invoice.total) : null} />
                                <Row label={tr("Balance")} value={facts.invoice ? money(facts.invoice.balance) : null} />
                                <Row label={tr("Status")} value={facts.receipt?.status || facts.invoice?.status || facts.report_card?.status} />
                            </dl>
                            <p className="text-xs text-gray-500">{tr("Compare these details with the paper. Any difference means the document was altered.")}</p>
                        </>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}
