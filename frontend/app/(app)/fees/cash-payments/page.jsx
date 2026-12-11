import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Wallet } from "lucide-react";
import { api, ApiError } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
const PURPOSES = [
    { value: "TUITION", label: "Scolarité" },
    { value: "REGISTRATION", label: "Inscription" },
    { value: "UNIFORM", label: "Uniforme" },
    { value: "PTA", label: "APE" },
    { value: "EXAM", label: "Examen" },
    { value: "OTHER", label: "Autre" },
];
const METHODS = [
    { value: "CASH", label: "Espèces" },
    { value: "BANK", label: "Banque" },
];
const formatAmount = (value) => `${new Intl.NumberFormat("fr-FR").format(value)} XAF`;
const today = () => new Date().toISOString().slice(0, 10);
export default function CashPaymentsPage() {
    const [invoices, setInvoices] = useState([]);
    const [studentNames, setStudentNames] = useState({});
    const [loading, setLoading] = useState(false);
    const [submitting, setSubmitting] = useState(false);
    const [loadError, setLoadError] = useState(null);
    const [formError, setFormError] = useState(null);
    const [success, setSuccess] = useState(null);
    const [invoiceId, setInvoiceId] = useState("");
    const [amount, setAmount] = useState("");
    const [method, setMethod] = useState("CASH");
    const [purpose, setPurpose] = useState("TUITION");
    const [receivedAt, setReceivedAt] = useState(today());
    const [notes, setNotes] = useState("");
    const openInvoices = useMemo(() => invoices.filter((invoice) => invoice.balance > 0 && invoice.status !== "PAID"), [invoices]);
    const selectedInvoice = useMemo(() => openInvoices.find((invoice) => String(invoice.id) === invoiceId) || null, [openInvoices, invoiceId]);
    const load = useCallback(async () => {
        setLoading(true);
        setLoadError(null);
        try {
            const [invoiceData, studentData] = await Promise.all([
                api.get("/fees/invoices?limit=200"),
                api.get("/admission/students").catch(() => []),
            ]);
            setInvoices(invoiceData || []);
            const names = {};
            (studentData || []).forEach((student) => {
                names[student.id] = student.name;
            });
            setStudentNames(names);
        }
        catch (e) {
            setLoadError(e instanceof Error ? e.message : "Impossible de charger les factures");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => {
        load();
    }, [load]);
    const handleSubmit = async (event) => {
        event.preventDefault();
        setFormError(null);
        setSuccess(null);
        if (!selectedInvoice) {
            setFormError("Choisissez une facture.");
            return;
        }
        const parsedAmount = Number(amount);
        if (!Number.isInteger(parsedAmount) || parsedAmount <= 0) {
            setFormError("Le montant doit être un nombre entier supérieur à zéro.");
            return;
        }
        if (parsedAmount > selectedInvoice.balance) {
            setFormError(`Le montant dépasse le solde de la facture (${formatAmount(selectedInvoice.balance)}).`);
            return;
        }
        if (!receivedAt) {
            setFormError("Indiquez la date de réception.");
            return;
        }
        setSubmitting(true);
        try {
            const payment = await api.post("/fees/payments/cash", {
                invoice_id: selectedInvoice.id,
                amount: parsedAmount,
                method,
                purpose,
                received_at: receivedAt,
                notes: notes.trim() || undefined,
            });
            setSuccess(payment);
            setAmount("");
            setNotes("");
            await load();
        }
        catch (e) {
            if (e instanceof ApiError && e.status === 403) {
                setFormError("Seul le bursar peut enregistrer des paiements en espèces.");
            }
            else {
                setFormError(e instanceof Error ? e.message : "Enregistrement impossible");
            }
        }
        finally {
            setSubmitting(false);
        }
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: "Paiements en esp\u00E8ces" }), _jsx("p", { className: "text-sm text-gray-500", children: "Enregistrez un paiement re\u00E7u en esp\u00E8ces ou par banque sur une facture ouverte." })] }), _jsx(Button, { asChild: true, variant: "outline", size: "sm", children: _jsxs(Link, { href: "/fees/invoices", children: [_jsx(ArrowLeft, { className: "mr-2 h-4 w-4" }), "Retour aux factures"] }) })] }), loadError && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: loadError }) })), success && (_jsx(Alert, { children: _jsxs(AlertDescription, { children: ["Paiement #", success.id, " enregistr\u00E9 : ", formatAmount(success.amount), " pour la facture #", success.invoice_id, success.receipt_number ? ` (reçu ${success.receipt_number})` : "", "."] }) })), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { className: "flex items-center gap-2 text-base", children: [_jsx(Wallet, { className: "h-4 w-4" }), "Nouveau paiement"] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: handleSubmit, className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { className: "space-y-1 sm:col-span-2", children: [_jsx(Label, { htmlFor: "invoice", children: "Facture" }), _jsxs("select", { id: "invoice", value: invoiceId, onChange: (event) => {
                                                setInvoiceId(event.target.value);
                                                setAmount("");
                                            }, disabled: loading || openInvoices.length === 0, className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: [_jsx("option", { value: "", children: openInvoices.length === 0 && !loading
                                                        ? tx("common.aucune-facture-ouverte")
                                                        : "" }), openInvoices.map((invoice) => (_jsxs("option", { value: invoice.id, children: ["#", invoice.id, " - ", studentNames[invoice.student_id] || `Élève #${invoice.student_id}`, " -", " ", invoice.academic_year, " - solde ", formatAmount(invoice.balance)] }, invoice.id)))] }), selectedInvoice && (_jsxs("p", { className: "text-xs text-gray-500", children: ["Total ", formatAmount(selectedInvoice.total_amount), " - pay\u00E9", " ", formatAmount(selectedInvoice.paid_amount), " - solde", " ", formatAmount(selectedInvoice.balance)] }))] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "amount", children: "Montant (XAF)" }), _jsx(Input, { id: "amount", type: "number", inputMode: "numeric", min: 1, max: selectedInvoice?.balance, step: 1, value: amount, onChange: (event) => setAmount(event.target.value), disabled: !selectedInvoice, placeholder: "0" })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "received-at", children: "Date de r\u00E9ception" }), _jsx(Input, { id: "received-at", type: "date", value: receivedAt, onChange: (event) => setReceivedAt(event.target.value), max: today() })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "method", children: "Mode de paiement" }), _jsx("select", { id: "method", value: method, onChange: (event) => setMethod(event.target.value), className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: METHODS.map((item) => (_jsx("option", { value: item.value, children: item.label }, item.value))) })] }), _jsxs("div", { className: "space-y-1", children: [_jsx(Label, { htmlFor: "purpose", children: "Motif" }), _jsx("select", { id: "purpose", value: purpose, onChange: (event) => setPurpose(event.target.value), className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm", children: PURPOSES.map((item) => (_jsx("option", { value: item.value, children: item.label }, item.value))) })] }), _jsxs("div", { className: "space-y-1 sm:col-span-2", children: [_jsx(Label, { htmlFor: "notes", children: "Notes (facultatif)" }), _jsx(Input, { id: "notes", value: notes, onChange: (event) => setNotes(event.target.value), maxLength: 500, placeholder: "R\u00E9f\u00E9rence, remarque..." })] }), formError && (_jsx("div", { className: "sm:col-span-2", children: _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: formError }) }) })), _jsx("div", { className: "sm:col-span-2 flex justify-end", children: _jsx(Button, { type: "submit", disabled: submitting || !selectedInvoice, children: submitting ? "Enregistrement..." : "Enregistrer le paiement" }) })] }) })] })] }));
}
