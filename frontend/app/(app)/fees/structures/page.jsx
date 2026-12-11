import { jsxs as _jsxs, jsx as _jsx } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYears } from "@/lib/academic/current-year";
import { useAuthStore } from "@/lib/store/auth";
import styles from "../../admin.module.css";
const emptyForm = { academic_year: "", class_id: "", fee_type: "TUITION", amount: "", description: "" };
const feeTypes = ["TUITION", "REGISTRATION", "UNIFORM", "PTA", "EXAM", "OTHER"];
const money = (value) => `${new Intl.NumberFormat("en-US").format(value)} XAF`;
export default function FeeStructuresPage() {
    const { user } = useAuthStore();
    const en = user?.language === "EN";
    const canEdit = ["SCHOOL_ADMIN", "PRINCIPAL"].includes(user?.role ?? "");
    const [rows, setRows] = useState([]);
    const [classes, setClasses] = useState([]);
    const [form, setForm] = useState({ ...emptyForm });
    const [editing, setEditing] = useState(null);
    const [query, setQuery] = useState("");
    const [year, setYear] = useState("");
    const [configuredYear, setConfiguredYear] = useState("");
    const [catalogYears, setCatalogYears] = useState([]);
    const [message, setMessage] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(true);
    const load = useCallback(async () => {
        setLoading(true);
        setError(null);
        try {
            const params = new URLSearchParams({ limit: "1000" });
            if (year)
                params.set("academic_year", year);
            const [structureRows, classRows] = await Promise.all([
                api.get(`/fees/structures?${params.toString()}`),
                api.get("/academic/classes"),
            ]);
            setRows(structureRows);
            setClasses(classRows);
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not load fee structures");
        }
        finally {
            setLoading(false);
        }
    }, [year]);
    useEffect(() => { void load(); }, [load]);
    useEffect(() => {
        readInstitutionAcademicYears().then((catalog) => {
            setCatalogYears(catalog.years);
            const value = catalog.academic_year || catalog.years[0] || "";
            if (!value)
                return;
            setConfiguredYear(value);
            setYear(value);
            setForm((current) => (current.academic_year ? current : { ...current, academic_year: value }));
        });
    }, []);
    const years = catalogYears;
    const filtered = useMemo(() => {
        const term = query.trim().toLowerCase();
        if (!term)
            return rows;
        return rows.filter((row) => [row.fee_type, row.academic_year, row.description, row.class_id]
            .some((value) => String(value ?? "").toLowerCase().includes(term)));
    }, [query, rows]);
    const className = (id) => classes.find((item) => item.id === id)?.name ?? `Class #${id}`;
    const save = async () => {
        setMessage(null);
        setError(null);
        const body = {
            academic_year: form.academic_year,
            class_id: Number(form.class_id),
            fee_type: form.fee_type,
            amount: Number(form.amount),
            description: form.description || null,
        };
        try {
            if (editing !== null)
                await api.patch(`/fees/structures/${editing}`, { fee_type: body.fee_type, amount: body.amount, description: body.description });
            else
                await api.post("/fees/structures", body);
            setForm({ ...emptyForm });
            setEditing(null);
            setMessage(editing !== null ? "Fee structure updated." : "Fee structure created.");
            await load();
        }
        catch (caught) {
            setError(caught instanceof Error ? caught.message : "Could not save fee structure");
        }
    };
    return (_jsxs("div", { className: styles.page, children: [_jsxs("div", { className: styles.crumb, children: ["EduSphere / ", tx("navigation.tenant-workspace"), " / ", tx("common.fee-structures")] }), _jsxs("div", { className: styles.head, children: [_jsxs("div", { children: [_jsxs("div", { className: `${styles.tag} ${styles.tagTenant}`, children: ["TENANT VIEW \u00B7 ", user?.institutionName || "INSTITUTION"] }), _jsx("h1", { children: tx("common.fee-structures") }), _jsx("p", { children: tx("common.define-billable-fee-items-by-academic-year-and-class-invoice") })] }), canEdit && _jsx("div", { className: styles.actions, children: _jsxs("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => { setForm({ ...emptyForm, academic_year: configuredYear || years[0] || "" }); setEditing(null); }, children: ["\uFF0B ", tx("common.new-fee-item")] }) })] }), !canEdit && _jsx("div", { className: styles.notice, children: tx("common.you-have-read-only-access-to-fee-structures") }), message && _jsx("div", { className: styles.notice, children: message }), error && _jsx("div", { className: styles.error, children: error }), _jsxs("section", { className: styles.panel, children: [_jsxs("div", { className: styles.panelHead, children: [_jsx("h3", { children: editing !== null ? (tx("common.edit-fee-item")) : (tx("common.create-fee-item")) }), _jsxs("span", { className: `${styles.pill} ${styles.pillBlue}`, children: [rows.length, " records"] })] }), _jsxs("div", { className: styles.formGrid, children: [_jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Academic year" }), _jsxs("select", { className: styles.input, value: form.academic_year, disabled: editing !== null || !canEdit, onChange: (event) => setForm({ ...form, academic_year: event.target.value }), children: years.map((item) => _jsx("option", { value: item, children: item }, item)) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Class" }), _jsxs("select", { className: styles.input, value: form.class_id, disabled: editing !== null || !canEdit, onChange: (event) => setForm({ ...form, class_id: event.target.value }), children: [_jsx("option", { value: "", children: "Select class" }), classes.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Fee type" }), _jsx("select", { className: styles.input, value: form.fee_type, disabled: !canEdit, onChange: (event) => setForm({ ...form, fee_type: event.target.value }), children: feeTypes.map((type) => _jsx("option", { children: type }, type)) })] }), _jsxs("div", { className: styles.field, children: [_jsx("label", { children: "Amount (XAF)" }), _jsx("input", { className: styles.input, type: "number", value: form.amount, disabled: !canEdit, onChange: (event) => setForm({ ...form, amount: event.target.value }) })] }), _jsxs("div", { className: `${styles.field} ${styles.fieldFull}`, children: [_jsx("label", { children: "Description" }), _jsx("textarea", { className: styles.input, value: form.description, disabled: !canEdit, onChange: (event) => setForm({ ...form, description: event.target.value }) })] })] }), canEdit && _jsxs("div", { className: styles.formActions, children: [editing !== null && _jsx("button", { className: styles.btn, onClick: () => { setEditing(null); setForm({ ...emptyForm }); }, children: "Cancel" }), _jsx("button", { className: `${styles.btn} ${styles.btnPrimary}`, onClick: () => void save(), children: editing !== null ? "Save changes" : "Create fee item" })] })] }), _jsxs("section", { className: styles.panel, children: [_jsx("div", { className: styles.panelHead, children: _jsx("h3", { children: tx("common.registered-fee-items") }) }), _jsxs("div", { className: styles.toolbar, children: [_jsx("input", { className: styles.search, value: query, onChange: (event) => setQuery(event.target.value), placeholder: tx("finance.search-fee-items") }), _jsxs("select", { className: styles.filter, value: year, onChange: (event) => setYear(event.target.value), children: years.map((item) => _jsx("option", { value: item, children: item }, item)) })] }), loading ? _jsx("div", { className: styles.empty, children: "Loading\u2026" }) : filtered.length === 0 ? _jsx("div", { className: styles.empty, children: tx("common.no-fee-structures-found") }) : (_jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsxs("tr", { children: [_jsx("th", { children: tx("academic.academic-year") }), _jsx("th", { children: tx("common.class") }), _jsx("th", { children: tx("common.fee-type") }), _jsx("th", { children: tx("common.amount") }), _jsx("th", { children: tx("common.description") }), canEdit && _jsx("th", { children: tx("common.actions") })] }) }), _jsx("tbody", { children: filtered.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: row.academic_year }) }), _jsx("td", { children: className(row.class_id) }), _jsx("td", { children: _jsx("span", { className: `${styles.pill} ${styles.pillBlue}`, children: row.fee_type }) }), _jsx("td", { children: money(row.amount) }), _jsx("td", { children: row.description ?? "—" }), canEdit && _jsx("td", { children: _jsx("button", { className: `${styles.btn} ${styles.btnSmall}`, onClick: () => {
                                                        setEditing(row.id);
                                                        setForm({ academic_year: row.academic_year, class_id: String(row.class_id), fee_type: row.fee_type, amount: String(row.amount), description: row.description ?? "" });
                                                    }, children: tx("common.edit") }) })] }, row.id))) })] }) })), _jsx("div", { className: styles.footerNote, children: tx("common.amounts-are-stored-in-xaf-cents-and-displayed-in-xaf") })] })] }));
}
