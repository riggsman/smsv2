import { jsx as _jsx, jsxs as _jsxs, Fragment as _Fragment } from "react/jsx-runtime";
import { useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import styles from "./proprietor.module.css";
export function PageHead({ eyebrow, title, subtitle, children, }) {
    return (_jsxs("div", { className: styles.pageHead, children: [_jsxs("div", { children: [_jsx("div", { className: styles.eyebrow, children: eyebrow }), _jsx("h1", { className: styles.title, children: title }), _jsx("p", { className: styles.sub, children: subtitle })] }), children ? _jsx("div", { className: `${styles.actions} ${styles.noPrint}`, children: children }) : null] }));
}
export function PrintButton({ label = "Print / PDF" }) {
    return (_jsx("button", { type: "button", className: styles.btn, onClick: () => window.print(), children: label }));
}
export function ExportButton({ label, path, filename, query }) {
    const [busy, setBusy] = useState(false);
    const [error, setError] = useState(null);
    const run = async () => {
        const params = new URLSearchParams();
        Object.entries(query || {}).forEach(([key, value]) => {
            if (value != null && String(value).trim() && String(value) !== "all")
                params.set(key, String(value));
        });
        const suffix = params.toString() ? `?${params.toString()}` : "";
        setBusy(true);
        setError(null);
        try {
            await api.download(`${path}${suffix}`, filename);
        }
        catch (caught) {
            setError(caught.message || "Unable to export");
        }
        finally {
            setBusy(false);
        }
    };
    return (_jsxs("div", { children: [_jsx("button", { type: "button", className: styles.btn, onClick: run, disabled: busy, children: busy ? "Exporting…" : label }), error ? _jsx("p", { className: styles.note, children: error }) : null] }));
}
export function KpiGrid({ children }) {
    return _jsx("div", { className: styles.kpis, children: children });
}
export function Kpi({ href, label, value, note, trend, }) {
    const body = (_jsxs(_Fragment, { children: [_jsx("div", { className: styles.kpiLabel, children: label }), _jsx("div", { className: styles.kpiValue, children: value }), trend ? _jsx("div", { className: trend.positive ? styles.positive : styles.negative, children: trend.text }) : null, note ? _jsx("div", { className: styles.kpiFoot, children: note }) : null] }));
    if (href) {
        return (_jsx(Link, { href: href, className: styles.kpi, children: body }));
    }
    return _jsx("div", { className: styles.kpi, children: body });
}
export function Section({ title, subtitle, action, children, }) {
    return (_jsxs("section", { className: styles.section, children: [_jsxs("div", { className: styles.sectionHead, children: [_jsxs("div", { children: [_jsx("h2", { children: title }), subtitle ? _jsx("p", { className: styles.sub, children: subtitle }) : null] }), action] }), children] }));
}
export function Card({ children }) {
    return _jsx("div", { className: styles.card, children: children });
}
export function CardHead({ title, subtitle, extra, }) {
    return (_jsxs("div", { className: styles.cardHead, children: [_jsxs("div", { children: [_jsx("h3", { className: styles.cardTitle, children: title }), subtitle ? _jsx("p", { className: styles.cardSub, children: subtitle }) : null] }), extra] }));
}
const PILL = {
    good: styles.pill,
    watch: `${styles.pill} ${styles.pillWatch}`,
    bad: `${styles.pill} ${styles.pillBad}`,
    info: `${styles.pill} ${styles.pillInfo}`,
    neutral: `${styles.pill} ${styles.pillInfo}`,
};
export function Pill({ tone = "good", children }) {
    return _jsx("span", { className: PILL[tone], children: children });
}
export function Meter({ value }) {
    if (value == null)
        return _jsx("span", { children: "\u2014" });
    const width = Math.max(0, Math.min(100, value));
    return (_jsx("div", { className: styles.meter, "aria-hidden": "true", children: _jsx("span", { style: { width: `${width}%` } }) }));
}
export function Table({ head, children }) {
    return (_jsx("div", { className: styles.tableWrap, children: _jsxs("table", { className: styles.table, children: [_jsx("thead", { children: _jsx("tr", { children: head.map((label) => (_jsx("th", { children: label }, label))) }) }), _jsx("tbody", { children: children })] }) }));
}
export function Empty({ children }) {
    return _jsx("div", { className: styles.empty, children: children });
}
export function GenderDonut({ male, female, other, total, }) {
    const maleShare = total ? (male / total) * 100 : 0;
    const femaleShare = total ? (female / total) * 100 : 0;
    const background = total
        ? `conic-gradient(#15966b 0 ${maleShare}%, #7aa6e8 ${maleShare}% ${maleShare + femaleShare}%, #c5cec8 ${maleShare + femaleShare}% 100%)`
        : "#e7ece8";
    return (_jsxs("div", { className: styles.donutWrap, children: [_jsx("div", { className: styles.donut, style: { background }, children: _jsxs("div", { className: styles.donutCenter, children: [_jsx("b", { children: total.toLocaleString("fr-FR") }), _jsx("small", { children: "Enrolled" })] }) }), _jsxs("div", { className: styles.legend, children: [_jsxs("div", { className: styles.legendRow, children: [_jsx("i", { className: styles.swatch }), " Male ", _jsx("b", { children: male.toLocaleString("fr-FR") })] }), _jsxs("div", { className: styles.legendRow, children: [_jsx("i", { className: `${styles.swatch} ${styles.swatchBlue}` }), " Female ", _jsx("b", { children: female.toLocaleString("fr-FR") })] }), other > 0 ? (_jsxs("div", { className: styles.legendRow, children: [_jsx("i", { className: `${styles.swatch} ${styles.swatchMuted}` }), " Other / not recorded ", _jsx("b", { children: other.toLocaleString("fr-FR") })] })) : null] })] }));
}
export function TrendChart({ points, color = "#15966b", }) {
    if (!points.length)
        return _jsx(Empty, { children: "Nothing to chart for this filter." });
    const width = 560;
    const height = 210;
    const max = Math.max(1, ...points.map((point) => point.value));
    const coords = points.map((point, index) => {
        const x = points.length === 1 ? width / 2 : 48 + (index * (width - 80)) / (points.length - 1);
        const y = 24 + (1 - point.value / max) * 150;
        return { ...point, x, y };
    });
    const line = coords.map((point) => `${point.x},${point.y}`).join(" ");
    const area = `${coords[0].x},174 ${line} ${coords[coords.length - 1].x},174`;
    return (_jsxs("svg", { className: styles.chart, viewBox: `0 0 ${width} ${height}`, role: "img", children: [[0, 1, 2, 3, 4].map((step) => {
                const y = 24 + step * 37.5;
                return _jsx("line", { x1: "40", x2: "540", y1: y, y2: y, stroke: "#edf1ee" }, step);
            }), _jsx("polygon", { points: area, fill: color, opacity: "0.12" }), _jsx("polyline", { points: line, fill: "none", stroke: color, strokeWidth: "3", strokeLinejoin: "round", strokeLinecap: "round" }), coords.map((point) => (_jsxs("g", { children: [_jsx("circle", { cx: point.x, cy: point.y, r: "4", fill: color }), _jsx("text", { x: point.x, y: "198", textAnchor: "middle", children: point.label })] }, point.label)))] }));
}
export function SplitBars({ rows }) {
    if (!rows.length)
        return _jsx(Empty, { children: "No class enrolment for this year." });
    const max = Math.max(1, ...rows.flatMap((row) => [row.male, row.female]));
    return (_jsxs("div", { className: styles.bars, children: [_jsxs("div", { className: styles.legendRow, children: [_jsx("i", { className: styles.swatch }), " Male ", _jsx("i", { className: `${styles.swatch} ${styles.swatchBlue}` }), " Female"] }), rows.map((row) => (_jsxs("div", { className: styles.barRow, children: [_jsx("span", { children: row.label }), _jsx("span", { className: styles.barTrack, children: _jsx("span", { className: styles.barMale, style: { width: `${(row.male / max) * 100}%` } }) }), _jsx("span", { className: styles.barTrack, children: _jsx("span", { className: styles.barFemale, style: { width: `${(row.female / max) * 100}%` } }) })] }, row.label)))] }));
}
const HEALTH_TONE = {
    good: styles.toneGood,
    watch: styles.toneWatch,
    bad: styles.toneBad,
    neutral: styles.toneNeutral,
    info: styles.toneNeutral,
};
export function HealthGrid({ items, }) {
    return (_jsx("div", { className: styles.health, children: items.map((item) => (_jsxs("div", { className: `${styles.healthItem} ${HEALTH_TONE[item.tone]}`, children: [_jsx("div", { className: styles.statLabel, children: item.label }), _jsx("strong", { children: item.value }), _jsx("div", { className: styles.kpiFoot, children: item.detail })] }, item.id))) }));
}
export function AlertList({ items, }) {
    if (!items.length)
        return _jsx(Empty, { children: "No management alerts for this filter." });
    return (_jsx("div", { children: items.map((item) => (_jsxs("div", { className: styles.alert, children: [_jsx("div", { className: `${styles.alertIcon} ${item.tone === "bad" ? styles.iconBad : item.tone === "info" ? styles.iconInfo : ""}`, children: item.tone === "bad" ? "!" : item.tone === "info" ? "i" : "•" }), _jsxs("div", { className: styles.alertGrow, children: [_jsx("b", { children: item.title }), _jsx("small", { children: item.detail })] }), item.href ? (_jsx(Link, { href: item.href, className: styles.link, children: item.tag })) : (_jsx(Pill, { tone: item.tone, children: item.tag }))] }, item.id))) }));
}
export function StatGrid({ items, }) {
    return (_jsx("div", { className: styles.stats, children: items.map((item) => {
            const value = _jsx("div", { className: `${styles.statValue} ${item.tone === "bad" ? styles.valueBad : item.tone === "good" ? styles.valueGood : ""}`, children: item.value });
            const body = (_jsxs(_Fragment, { children: [_jsx("div", { className: styles.statLabel, children: item.label }), value] }));
            return item.href ? (_jsx(Link, { href: item.href, className: styles.stat, children: body }, item.label)) : (_jsx("div", { className: styles.stat, children: body }, item.label));
        }) }));
}
export function DetailGrid({ rows }) {
    return (_jsx("div", { className: styles.detailGrid, children: rows.map((row) => (_jsxs("div", { children: [_jsx("small", { children: row.label }), _jsx("b", { children: row.value || "—" })] }, row.label))) }));
}
