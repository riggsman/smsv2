import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useMemo } from "react";
import { isUniversityInstitution } from "@/lib/academic/period";
import { useAuthStore } from "@/lib/store/auth";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { buildAcademics, buildAdmissions, buildAlerts, buildClasses, buildExpenditure, buildFinance, buildHealth, buildPopulation, buildStaff } from "./analytics";
import { AlertList, Card, HealthGrid, PageHead, Section } from "./ui";
export function AlertsView() {
    const { data, filters, years } = useProprietor();
    const university = isUniversityInstitution(useAuthStore((state) => state.user?.institutionTypeCode));
    const population = useMemo(() => buildPopulation(data, filters, years), [data, filters, years]);
    const staff = useMemo(() => buildStaff(data, filters), [data, filters]);
    const classes = useMemo(() => buildClasses(data, filters), [data, filters]);
    const academics = useMemo(() => buildAcademics(data, filters, years, { usesSemesters: university }), [data, filters, years, university]);
    const finance = useMemo(() => buildFinance(data, filters), [data, filters]);
    const expenditure = useMemo(() => buildExpenditure(data, filters), [data, filters]);
    const admissions = useMemo(() => buildAdmissions(data, filters), [data, filters]);
    const alerts = useMemo(() => buildAlerts(classes, academics, finance, admissions, expenditure), [classes, academics, finance, admissions, expenditure]);
    const health = useMemo(() => buildHealth(population, staff, academics, finance, expenditure), [population, staff, academics, finance, expenditure]);
    return (_jsxs("div", { className: styles.section, children: [_jsx(PageHead, { eyebrow: "School oversight", title: "Management alerts", subtitle: "These signals are calculated from the selected year. Capacity, fee and pass-rate thresholds are fixed until the school stores its own limits." }), _jsx(Section, { title: "School health", subtitle: "Five management dimensions for the current filter.", children: _jsx(HealthGrid, { items: health }) }), _jsx(Section, { title: "Items that may need attention", children: _jsx(Card, { children: _jsx(AlertList, { items: alerts }) }) })] }));
}
