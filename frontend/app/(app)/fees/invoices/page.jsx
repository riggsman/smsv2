import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Plus, RefreshCw, Search } from "lucide-react";
import { api } from "@/lib/api/client";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { AdjustmentsPanel } from "@/components/fees/adjustments-panel";
import { useAuthStore } from "@/lib/store/auth";
// Roles that may request and approve fee adjustments (decision 1: the bursar can approve).
const ADJUSTERS = new Set(["BURSAR", "PRINCIPAL", "SCHOOL_ADMIN", "INSTITUTION_ADMIN"]);
const formatAmount = (value) => `${new Intl.NumberFormat("fr-FR").format(value)} XAF`;
const formatDate = (value) => value ? new Date(value).toLocaleDateString("fr-FR") : "-";
const statusLabel = {
    OVERPAID: "Trop-perçu",
    PAID: "Payée",
    PARTIAL: "Partielle",
    UNPAID: "Impayée",
    OVERDUE: "En retard",
};
function statusClass(status) {
    if (status === "PAID")
        return "bg-green-100 text-green-700 border-green-200";
    if (status === "PARTIAL")
        return "bg-yellow-100 text-yellow-700 border-yellow-200";
    if (status === "OVERDUE")
        return "bg-red-100 text-red-700 border-red-200";
    return "bg-gray-100 text-gray-700 border-gray-200";
}
export default function InvoicesPage() {
    const role = useAuthStore((state) => state.user?.role);
    const [invoices, setInvoices] = useState([]);
    const [studentNames, setStudentNames] = useState({});
    const [query, setQuery] = useState("");
    const [statusFilter, setStatusFilter] = useState("ALL");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState(null);
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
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
            setError(e.message || "Impossible de charger les factures");
        }
        finally {
            setLoading(false);
        }
    }, []);
    useEffect(() => {
        load();
    }, [load]);
    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase();
        return invoices.filter((invoice) => {
            const matchesStatus = statusFilter === "ALL" || invoice.status === statusFilter;
            if (!matchesStatus)
                return false;
            if (!term)
                return true;
            const studentName = studentNames[invoice.student_id] || "";
            return (String(invoice.id).includes(term) ||
                String(invoice.student_id).includes(term) ||
                studentName.toLowerCase().includes(term) ||
                invoice.academic_year.toLowerCase().includes(term));
        });
    }, [invoices, studentNames, query, statusFilter]);
    const totals = useMemo(() => invoices.reduce((acc, invoice) => ({
        total: acc.total + invoice.total_amount,
        paid: acc.paid + invoice.paid_amount,
        balance: acc.balance + invoice.balance,
    }), { total: 0, paid: 0, balance: 0 }), [invoices]);
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-semibold text-gray-900", children: "Fees" }), _jsx("p", { className: "text-sm text-gray-500", children: "Suivez les factures, les paiements et les soldes des \u00E9l\u00E8ves." })] }), _jsxs("div", { className: "flex items-center gap-2", children: [_jsxs(Button, { variant: "outline", size: "sm", onClick: load, disabled: loading, children: [_jsx(RefreshCw, { className: "mr-2 h-4 w-4" }), "Actualiser"] }), _jsx(Button, { asChild: true, size: "sm", children: _jsxs(Link, { href: "/admission", children: [_jsx(Plus, { className: "mr-2 h-4 w-4" }), "Nouvelle inscription"] }) })] })] }), error && (_jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) })), _jsxs("div", { className: "grid gap-4 sm:grid-cols-3", children: [_jsxs(Card, { children: [_jsx(CardHeader, { className: "pb-2", children: _jsx(CardTitle, { className: "text-sm font-medium text-gray-500", children: "Total factur\u00E9" }) }), _jsx(CardContent, { children: _jsx("p", { className: "text-2xl font-semibold text-gray-900", children: formatAmount(totals.total) }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { className: "pb-2", children: _jsx(CardTitle, { className: "text-sm font-medium text-gray-500", children: "Total encaiss\u00E9" }) }), _jsx(CardContent, { children: _jsx("p", { className: "text-2xl font-semibold text-green-600", children: formatAmount(totals.paid) }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { className: "pb-2", children: _jsx(CardTitle, { className: "text-sm font-medium text-gray-500", children: "Solde restant" }) }), _jsx(CardContent, { children: _jsx("p", { className: "text-2xl font-semibold text-red-600", children: formatAmount(totals.balance) }) })] })] }), _jsxs(Card, { children: [_jsxs(CardHeader, { className: "gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsx(CardTitle, { className: "text-base", children: "Factures" }), _jsxs("div", { className: "flex flex-col gap-2 sm:flex-row sm:items-center", children: [_jsxs("div", { className: "relative", children: [_jsx(Search, { className: "pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-gray-400" }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: "Rechercher un \u00E9l\u00E8ve ou une facture", className: "pl-8 sm:w-64" })] }), _jsxs("select", { value: statusFilter, onChange: (event) => setStatusFilter(event.target.value), className: "h-10 rounded-md border border-input bg-background px-3 text-sm", children: [_jsx("option", { value: "ALL", children: "Tous les statuts" }), _jsx("option", { value: "PAID", children: "Pay\u00E9e" }), _jsx("option", { value: "PARTIAL", children: "Partielle" }), _jsx("option", { value: "UNPAID", children: "Impay\u00E9e" }), _jsx("option", { value: "OVERDUE", children: "En retard" })] })] })] }), _jsx(CardContent, { children: _jsx("div", { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full min-w-[720px] text-left text-sm", children: [_jsx("thead", { className: "border-b text-xs uppercase text-gray-500", children: _jsxs("tr", { children: [_jsx("th", { className: "px-3 py-2", children: "Facture" }), _jsx("th", { className: "px-3 py-2", children: "\u00C9l\u00E8ve" }), _jsx("th", { className: "px-3 py-2", children: "Ann\u00E9e" }), _jsx("th", { className: "px-3 py-2 text-right", children: "R\u00E9ductions" }), _jsx("th", { className: "px-3 py-2 text-right", children: "Total" }), _jsx("th", { className: "px-3 py-2 text-right", children: "Pay\u00E9" }), _jsx("th", { className: "px-3 py-2 text-right", children: "Solde" }), _jsx("th", { className: "px-3 py-2", children: "Statut" }), _jsx("th", { className: "px-3 py-2", children: "Cr\u00E9\u00E9e le" })] }) }), _jsxs("tbody", { children: [filtered.map((invoice) => (_jsxs("tr", { className: "border-b last:border-0 hover:bg-gray-50", children: [_jsxs("td", { className: "px-3 py-3 font-medium text-gray-900", children: ["#", invoice.id] }), _jsxs("td", { className: "px-3 py-3", children: [_jsx("div", { className: "font-medium text-gray-900", children: studentNames[invoice.student_id] || `Élève #${invoice.student_id}` }), _jsxs("div", { className: "text-xs text-gray-500", children: ["ID ", invoice.student_id] })] }), _jsx("td", { className: "px-3 py-3 text-gray-600", children: invoice.academic_year }), _jsx("td", { className: "px-3 py-3 text-right text-gray-600", children: invoice.adjustment_amount ? `${invoice.adjustment_amount > 0 ? "\u2212" : "+"}${formatAmount(Math.abs(invoice.adjustment_amount))}` : "-" }), _jsx("td", { className: "px-3 py-3 text-right", children: formatAmount(invoice.total_amount) }), _jsx("td", { className: "px-3 py-3 text-right text-green-600", children: formatAmount(invoice.paid_amount) }), _jsx("td", { className: "px-3 py-3 text-right font-medium text-red-600", children: formatAmount(invoice.balance) }), _jsx("td", { className: "px-3 py-3", children: _jsx(Badge, { className: statusClass(invoice.status), children: statusLabel[invoice.status] || invoice.status }) }), _jsx("td", { className: "px-3 py-3 text-gray-600", children: formatDate(invoice.created_at) })] }, invoice.id))), !loading && filtered.length === 0 && (_jsx("tr", { children: _jsx("td", { colSpan: 9, className: "px-3 py-8 text-center text-gray-500", children: "Aucune facture trouv\u00E9e." }) })), loading && (_jsx("tr", { children: _jsx("td", { colSpan: 9, className: "px-3 py-8 text-center text-gray-500", children: "Chargement..." }) }))] })] }) }) })] }), ADJUSTERS.has(role) && _jsx(AdjustmentsPanel, { invoices: invoices, studentNames: studentNames, onChanged: load })] }));
}
