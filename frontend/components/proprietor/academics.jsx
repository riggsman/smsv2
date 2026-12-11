import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo, useState } from "react";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { buildAcademics, formatPercent, HEALTH, PASS_PERCENT } from "./analytics";
import { Card, CardHead, Empty, Kpi, KpiGrid, PageHead, Pill, Section, StatGrid, Table } from "./ui";
function subjectTone(passRate, scores) {
    if (passRate == null || scores < HEALTH.subjectSample)
        return "info";
    if (passRate >= HEALTH.passGood)
        return "good";
    if (passRate >= HEALTH.passWatch)
        return "watch";
    return "bad";
}
function subjectLabel(passRate, scores) {
    const tone = subjectTone(passRate, scores);
    if (tone === "info")
        return "Too few scores";
    if (tone === "good")
        return "Good";
    if (tone === "watch")
        return "Monitor";
    return "Needs attention";
}
export function AcademicsView() {
    const { data, filters, years } = useProprietor();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const [classId, setClassId] = useState("all");
    const [subjectId, setSubjectId] = useState("all");
    const academics = useMemo(() => buildAcademics(data, filters, years, { classId, subjectId, usesSemesters: university }), [data, filters, years, classId, subjectId, university]);
    const terms = academics.byTerm.filter((row) => row.average != null);
    const first = terms[0];
    const last = terms[terms.length - 1];
    const interpretation = !first || !last || terms.length < 2
        ? `There are not enough approved results in this filter to compare ${university ? "semesters" : "terms"}.`
        : last.average > first.average + 0.5
            ? `The average moved from ${formatPercent(first.average)} in ${first.label} to ${formatPercent(last.average)} in ${last.label}.`
            : first.average > last.average + 0.5
                ? `The average fell from ${formatPercent(first.average)} in ${first.label} to ${formatPercent(last.average)} in ${last.label}.`
                : `The average stayed near ${formatPercent(last.average)} between ${first.label} and ${last.label}.`;
    return (_jsxs("div", { className: styles.section, children: [_jsxs(PageHead, { eyebrow: "Learning outcomes", title: "Academic performance", subtitle: `Approved scores only. A student passes at ${PASS_PERCENT}% or above. The year, term, class and subject filters all apply.`, children: [_jsxs("select", { className: styles.select, value: classId, onChange: (event) => setClassId(event.target.value), children: [_jsx("option", { value: "all", children: "All classes" }), data.classes.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] }), _jsxs("select", { className: styles.select, value: subjectId, onChange: (event) => setSubjectId(event.target.value), children: [_jsx("option", { value: "all", children: "All subjects" }), data.subjects.map((item) => _jsx("option", { value: item.id, children: item.name }, item.id))] })] }), _jsxs(KpiGrid, { children: [_jsx(Kpi, { label: "Overall average", value: formatPercent(academics.average), note: `${academics.scored} approved scores` }), _jsx(Kpi, { label: "Pass rate", value: formatPercent(academics.passRate), note: `${academics.passed} students passed` }), _jsx(Kpi, { label: "Failure rate", value: formatPercent(academics.failRate), note: `${academics.failed} students below ${PASS_PERCENT}%` }), _jsx(Kpi, { label: "Best performing class", value: academics.bestClass || "—", note: academics.bestSubject ? `Best subject: ${academics.bestSubject}` : "No subject result" })] }), _jsx(Section, { title: "Performance per class", subtitle: "Highest and lowest are student averages.", children: _jsx(Card, { children: academics.byClass.length === 0 ? _jsx(Empty, { children: "No approved class results for this filter." }) : (_jsx(Table, { head: ["Class", "Average", "Pass rate", "Failure rate", "Highest", "Lowest", "Passed", "Failed"], children: academics.byClass.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: row.className }) }), _jsx("td", { children: formatPercent(row.average) }), _jsx("td", { children: formatPercent(row.passRate) }), _jsx("td", { children: formatPercent(row.failRate) }), _jsx("td", { children: formatPercent(row.highest) }), _jsx("td", { children: formatPercent(row.lowest) }), _jsx("td", { children: row.passed }), _jsx("td", { children: row.failed })] }, row.className))) })) }) }), _jsx(Section, { title: "Subject performance", subtitle: "Pass rate is the share of approved scores at or above 50%.", children: _jsx(Card, { children: academics.bySubject.length === 0 ? _jsx(Empty, { children: "No approved subject results for this filter." }) : (_jsx(Table, { head: ["Subject", "Average", "Pass rate", "Failure rate", "Performance"], children: academics.bySubject.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: row.subject }) }), _jsx("td", { children: formatPercent(row.average) }), _jsx("td", { children: formatPercent(row.passRate) }), _jsx("td", { children: formatPercent(row.failRate) }), _jsx("td", { children: _jsx(Pill, { tone: subjectTone(row.passRate, row.scores), children: subjectLabel(row.passRate, row.scores) }) })] }, row.subject))) })) }) }), _jsxs("div", { className: styles.gridEven, children: [_jsxs(Card, { children: [_jsx(CardHead, { title: "Performance by term", subtitle: "Averages for the selected year and class" }), _jsx(StatGrid, { items: academics.byTerm.map((row) => ({ label: row.label, value: formatPercent(row.average) })) })] }), _jsxs(Card, { children: [_jsx(CardHead, { title: "Interpretation" }), _jsx("p", { className: styles.sub, children: interpretation }), academics.declining.length > 0 ? (_jsxs("div", { className: styles.detail, children: [_jsx("h3", { children: "Subjects with a lower pass rate than last year" }), academics.declining.map((row) => (_jsxs("p", { className: styles.sub, children: [row.subject, ": ", formatPercent(row.previous), " to ", formatPercent(row.current)] }, row.subject)))] })) : _jsx("p", { className: styles.note, children: "No subject with enough scores shows a lower pass rate than the previous year." })] })] }), _jsx(Section, { title: "Performance by academic year", subtitle: "Whole-school comparison. The term filter is not applied here.", children: _jsx(Card, { children: academics.byYear.every((row) => row.average == null) ? _jsx(Empty, { children: "No approved results across academic years." }) : (_jsx(Table, { head: ["Academic year", "Average", "Pass rate"], children: academics.byYear.map((row) => (_jsxs("tr", { children: [_jsx("td", { children: _jsx("b", { children: row.year }) }), _jsx("td", { children: formatPercent(row.average) }), _jsx("td", { children: formatPercent(row.passRate) })] }, row.year))) })) }) }), _jsxs("p", { className: styles.note, children: ["Status colours use a ", HEALTH.passGood, "% good threshold and a ", HEALTH.passWatch, "% monitor threshold."] })] }));
}
