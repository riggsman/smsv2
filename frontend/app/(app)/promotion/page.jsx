import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { classLevelForInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { followingAcademicYear, readInstitutionAcademicYear } from "@/lib/academic/current-year";
import { promotionRuleSchema, promotionRunSchema, promotionResultAdjustSchema, trackChoiceSchema, } from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import Select from "@/components/ui/react-select";
import { alertDialog } from "@/lib/dialog";
export default function Promotion() {
    const { user } = useAuthStore();
    const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
    const [activeTab, setActiveTab] = useState("rules");
    // State
    const [rules, setRules] = useState([]);
    const [results, setResults] = useState([]);
    const [runResult, setRunResult] = useState(null);
    const [error, setError] = useState(null);
    const [loading, setLoading] = useState(false);
    const [institutionLevel, setInstitutionLevel] = useState("");
    const [institutionLevelLabel, setInstitutionLevelLabel] = useState("");
    // Forms
    const ruleForm = useForm({
        resolver: zodResolver(promotionRuleSchema),
        defaultValues: {
            academic_year: "",
            level: "SECONDARY",
            class_from: "",
            min_average: 10,
            max_failed_subjects: 2,
            min_attendance: 75,
            fees_must_be_paid: false,
            exam_required: "",
            repeat_limit: 2,
        },
    });
    const runForm = useForm({
        resolver: zodResolver(promotionRunSchema),
        defaultValues: { year_from: "", year_to: "" },
    });
    const adjustForm = useForm({
        resolver: zodResolver(promotionResultAdjustSchema),
        defaultValues: { decision: "PROMOTED", reason: "" },
    });
    const trackChoiceForm = useForm({
        resolver: zodResolver(trackChoiceSchema),
        defaultValues: { student_id: 0, year_from: "", year_to: "", track: "", series: "" },
    });
    useEffect(() => {
        fetchRules();
        fetchResults();
    }, []);
    useEffect(() => {
        api.get("/institution/profile")
            .then((profile) => {
            const level = classLevelForInstitution(profile?.institution_type_code);
            setInstitutionLevel(level);
            setInstitutionLevelLabel(profile?.institution_type_name || level);
            ruleForm.setValue("level", level);
        })
            .catch(() => {
            setInstitutionLevel("");
            setInstitutionLevelLabel("");
        });
        readInstitutionAcademicYear().then((year) => {
            if (!year)
                return;
            const next = followingAcademicYear(year);
            ruleForm.setValue("academic_year", year);
            runForm.setValue("year_from", year);
            if (next)
                runForm.setValue("year_to", next);
            trackChoiceForm.setValue("year_from", year);
            if (next)
                trackChoiceForm.setValue("year_to", next);
        });
    }, []);
    const fetchRules = async () => {
        try {
            const res = await api.get("/promotion/rules");
            setRules(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load promotion rules");
        }
    };
    const fetchResults = async () => {
        try {
            const res = await api.get("/promotion/results");
            setResults(res || []);
        }
        catch (e) {
            setError(e.message || "Failed to load promotion results");
        }
    };
    const handleRuleSubmit = async (values) => {
        try {
            await api.post("/promotion/rules", { ...values, level: institutionLevel });
            ruleForm.reset();
            ruleForm.setValue("level", institutionLevel);
            await fetchRules();
        }
        catch (e) {
            setError(e.message || "Failed to create promotion rule");
        }
    };
    const handleRunSubmit = async (values) => {
        setLoading(true);
        try {
            const res = await api.post("/promotion/run", values);
            setRunResult(res);
            await fetchResults();
        }
        catch (e) {
            setError(e.message || "Promotion run failed");
        }
        finally {
            setLoading(false);
        }
    };
    const handleAdjustSubmit = async (values, resultId) => {
        try {
            await api.patch(`/promotion/results/${resultId}`, values);
            adjustForm.reset();
            await fetchResults();
        }
        catch (e) {
            setError(e.message || "Failed to adjust result");
        }
    };
    const handleTrackChoiceSubmit = async (values) => {
        try {
            await api.post("/promotion/track-choice", values);
            trackChoiceForm.reset();
        }
        catch (e) {
            setError(e.message || "Failed to save track choice");
        }
    };
    const t = {
        rules: tx("common.promotion-rules"),
        run: tx("common.run-promotion-2"),
        results: tx("common.results"),
        trackChoice: tx("common.track-series-choice"),
        add: tx("common.add"),
        runBtn: tx("common.run-promotion"),
        approve: tx("common.approve"),
        adjust: tx("common.adjust"),
        choose: tx("common.choose"),
        edit: tx("common.edit"),
        actions: tx("common.actions"),
        academicYear: tx("common.academic-year-2"),
        level: tx("common.level"),
        classFrom: tx("common.current-class"),
        minAverage: tx("common.min-average"),
        maxFailed: tx("common.max-failed-subjects"),
        minAttendance: tx("common.min-attendance"),
        feesPaid: tx("common.fees-must-be-paid"),
        exam: tx("common.exam-required"),
        repeatLimit: tx("common.repeat-limit"),
        yearFrom: tx("common.year-from"),
        yearTo: tx("common.year-to"),
        student: tx("common.student"),
        average: tx("common.average"),
        decision: tx("platform.decision"),
        reason: tx("common.reason"),
        track: tx("common.track"),
        series: tx("common.series"),
        promoted: tx("common.promoted"),
        repeat: tx("common.repeat"),
        council: tx("common.council"),
        blocked: tx("common.blocked"),
        graduated: tx("common.graduated"),
        noData: tx("common.no-data"),
    };
    const decisionBadge = (d) => {
        const variants = {
            PROMOTED: "default",
            REPEAT: "secondary",
            COUNCIL: "outline",
            BLOCKED: "destructive",
            GRADUATED: "default",
        };
        return _jsx(Badge, { variant: (variants[d] || "secondary"), children: d });
    };
    return (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { children: [_jsx("h1", { className: "text-2xl font-bold", children: tx("common.student-promotion") }), _jsx("p", { className: "text-gray-600", children: tx("common.rules-promotion-engine-results-and-track-series-choice") })] }), error && _jsx(Alert, { variant: "destructive", children: _jsx(AlertDescription, { children: error }) }), _jsx("div", { className: "flex gap-2", children: ["rules", "run", "results", "trackChoice"].map((tab) => (_jsx(Button, { onClick: () => setActiveTab(tab), variant: activeTab === tab ? "default" : "outline", className: "text-sm", children: t[tab] }, tab))) }), activeTab === "rules" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.rules }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.level }), _jsx("th", { className: "text-left pb-2", children: t.classFrom }), _jsx("th", { className: "text-left pb-2", children: t.minAverage }), _jsx("th", { className: "text-left pb-2", children: t.maxFailed }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: rules.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 5, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (rules.map((r) => (_jsxs("tr", { className: "border-b", children: [_jsx("td", { className: "py-2", children: r.level }), _jsx("td", { className: "py-2", children: r.class_from }), _jsx("td", { className: "py-2", children: r.min_average }), _jsx("td", { className: "py-2", children: r.max_failed_subjects }), _jsx("td", { className: "py-2", children: _jsx(Button, { variant: "ghost", size: "sm", children: t.edit }) })] }, r.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.add, " ", t.rules] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: ruleForm.handleSubmit(handleRuleSubmit), className: "space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.academicYear }), _jsx(Input, { ...ruleForm.register("academic_year"), placeholder: "2026-2027", readOnly: true })] }), _jsxs("div", { children: [_jsx(Label, { children: t.level }), _jsx(Input, { id: "promotion-level", value: institutionLevelLabel, readOnly: true, "aria-readonly": true })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.classFrom }), _jsx(Input, { ...ruleForm.register("class_from"), placeholder: "Form 1" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.minAverage }), _jsx(Input, { type: "number", ...ruleForm.register("min_average"), defaultValue: 10 })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.maxFailed }), _jsx(Input, { type: "number", ...ruleForm.register("max_failed_subjects"), defaultValue: 2 })] }), _jsxs("div", { children: [_jsx(Label, { children: t.minAttendance }), _jsx(Input, { type: "number", ...ruleForm.register("min_attendance"), defaultValue: 75 })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.feesPaid }), _jsx(Input, { ...ruleForm.register("fees_must_be_paid"), defaultValue: "false" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.exam }), _jsx(Input, { ...ruleForm.register("exam_required"), placeholder: "BEPC|Bac|None" })] })] }), _jsxs("div", { children: [_jsx(Label, { children: t.repeatLimit }), _jsx(Input, { type: "number", ...ruleForm.register("repeat_limit"), defaultValue: 2 })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: !institutionLevel, children: t.add })] }) })] })] })), activeTab === "run" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.run }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: tx("common.runs-the-promotion-engine-for-all-students-year-from-to") }), _jsxs("form", { onSubmit: runForm.handleSubmit(handleRunSubmit), className: "mt-6 space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.yearFrom }), _jsx(Input, { ...runForm.register("year_from"), placeholder: "2025-2026" }), runForm.formState.errors.year_from && (_jsx("p", { className: "text-sm text-red-600", children: runForm.formState.errors.year_from.message }))] }), _jsxs("div", { children: [_jsx(Label, { children: t.yearTo }), _jsx(Input, { ...runForm.register("year_to"), placeholder: "2026-2027" }), runForm.formState.errors.year_to && (_jsx("p", { className: "text-sm text-red-600", children: runForm.formState.errors.year_to.message }))] })] }), _jsx(Button, { type: "submit", className: "w-full", disabled: loading, children: loading ? (tx("common.processing")) : t.runBtn })] }), runResult && (_jsxs(Card, { className: "mt-4", children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: tx("common.promotion-results") }) }), _jsxs(CardContent, { className: "grid grid-cols-4 gap-4", children: [_jsxs("div", { className: "p-4 bg-green-50 rounded-lg", children: [_jsx("div", { className: "text-green-600 font-bold", children: runResult.promoted }), _jsx("div", { className: "text-xs text-green-700", children: t.promoted })] }), _jsxs("div", { className: "p-4 bg-yellow-50 rounded-lg", children: [_jsx("div", { className: "text-yellow-600 font-bold", children: runResult.repeat }), _jsx("div", { className: "text-xs text-yellow-700", children: t.repeat })] }), _jsxs("div", { className: "p-4 bg-orange-50 rounded-lg", children: [_jsx("div", { className: "text-orange-600 font-bold", children: runResult.council }), _jsx("div", { className: "text-xs text-orange-700", children: t.council })] }), _jsxs("div", { className: "p-4 bg-red-50 rounded-lg", children: [_jsx("div", { className: "text-red-600 font-bold", children: runResult.blocked }), _jsx("div", { className: "text-xs text-red-700", children: t.blocked })] })] })] }))] })] }) })), activeTab === "results" && (_jsxs("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: [_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.results }) }), _jsx(CardContent, { className: "overflow-x-auto", children: _jsxs("table", { className: "w-full text-sm", children: [_jsx("thead", { children: _jsxs("tr", { className: "border-b", children: [_jsx("th", { className: "text-left pb-2", children: t.student }), _jsx("th", { className: "text-left pb-2", children: t.yearFrom }), _jsx("th", { className: "text-left pb-2", children: t.yearTo }), _jsx("th", { className: "text-left pb-2", children: t.average }), _jsx("th", { className: "text-left pb-2", children: t.decision }), _jsx("th", { className: "text-left pb-2", children: t.actions })] }) }), _jsx("tbody", { children: results.length === 0 ? (_jsx("tr", { children: _jsx("td", { colSpan: 6, className: "text-center py-4 text-gray-500", children: t.noData }) })) : (results.map((r) => (_jsxs("tr", { className: "border-b", children: [_jsxs("td", { className: "py-2", children: ["#", r.student_id] }), _jsx("td", { className: "py-2", children: r.year_from }), _jsx("td", { className: "py-2", children: r.year_to }), _jsx("td", { className: "py-2", children: r.average?.toFixed(2) || "-" }), _jsx("td", { className: "py-2", children: decisionBadge(r.decision) }), _jsx("td", { className: "py-2", children: _jsx(Button, { variant: "ghost", size: "sm", onClick: () => {
                                                                // open adjust dialog (simplified)
                                                                alertDialog({ title: "Decision reason", message: r.reason || "No reason", tone: "info" });
                                                            }, children: t.adjust }) })] }, r.id)))) })] }) })] }), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsxs(CardTitle, { children: [t.adjust, " R\u00E9sultat"] }) }), _jsx(CardContent, { children: _jsxs("form", { onSubmit: (e) => {
                                        e.preventDefault();
                                        // Simplified: adjust last result
                                        if (results.length > 0) {
                                            handleAdjustSubmit({ decision: adjustForm.getValues("decision"), reason: adjustForm.getValues("reason") }, results[0].id);
                                        }
                                    }, className: "space-y-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.decision }), _jsx(Select, { options: [
                                                        { value: "PROMOTED", label: t.promoted },
                                                        { value: "REPEAT", label: t.repeat },
                                                        { value: "COUNCIL", label: t.council },
                                                        { value: "BLOCKED", label: t.blocked },
                                                        { value: "GRADUATED", label: t.graduated },
                                                    ], onChange: (o) => adjustForm.setValue("decision", o?.value ?? "PROMOTED"), placeholder: "Select decision", isClearable: false })] }), _jsxs("div", { children: [_jsx(Label, { children: t.reason }), _jsx(Input, { ...adjustForm.register("reason") })] }), _jsx(Button, { type: "submit", className: "w-full", children: t.approve })] }) })] })] })), activeTab === "trackChoice" && (_jsx("div", { className: "grid grid-cols-1 lg:grid-cols-2 gap-6", children: _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { children: t.trackChoice }) }), _jsxs(CardContent, { children: [_jsx("p", { className: "text-sm text-gray-600", children: tx("common.parents-pick-track-series-after-promotion-form-3-form-4") }), _jsxs("form", { onSubmit: trackChoiceForm.handleSubmit(handleTrackChoiceSubmit), className: "mt-6 space-y-4", children: [_jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.student }), _jsx(Input, { type: "number", ...trackChoiceForm.register("student_id") })] }), _jsxs("div", { children: [_jsx(Label, { children: t.yearFrom }), _jsx(Input, { ...trackChoiceForm.register("year_from"), placeholder: "2025-2026" })] })] }), _jsxs("div", { className: "grid grid-cols-2 gap-4", children: [_jsxs("div", { children: [_jsx(Label, { children: t.yearTo }), _jsx(Input, { ...trackChoiceForm.register("year_to"), placeholder: "2026-2027" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.track }), _jsx(Input, { ...trackChoiceForm.register("track"), placeholder: "GENERAL|ARTS|SCIENCES" })] }), _jsxs("div", { children: [_jsx(Label, { children: t.series }), _jsx(Input, { ...trackChoiceForm.register("series"), placeholder: "A1|C|D|S1..." })] })] }), _jsx(Button, { type: "submit", className: "w-full", children: t.choose })] })] })] }) }))] }));
}
