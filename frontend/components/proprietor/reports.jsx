import { useMemo, useState } from "react";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { api } from "@/lib/api/client";
import { buildReports } from "./analytics";
import { Card, CardHead, Empty, PageHead, Table } from "./ui";

export function ReportsView() {
    const { data, filters, years } = useProprietor();
    const reports = useMemo(() => buildReports(data, filters, years), [data, filters, years]);
    const [activeId, setActiveId] = useState(reports[0]?.id ?? "");
    const [busy, setBusy] = useState("");
    const [error, setError] = useState(null);
    const active = reports.find((report) => report.id === activeId) ?? reports[0];
    const head = (active?.rows[0] ?? []).map(String);
    const body = active?.rows.slice(1) ?? [];
    const download = async (fileFormat) => {
        if (!active)
            return;
        const params = new URLSearchParams();
        params.set("format", fileFormat);
        if (filters.year && filters.year !== "all")
            params.set("academic_year", filters.year);
        if (filters.term && filters.term !== "all")
            params.set("term", filters.term);
        const label = filters.year && filters.year !== "all" ? filters.year : "all-years";
        setBusy(fileFormat);
        setError(null);
        try {
            await api.download(`/exports/reports/${active.id}?${params.toString()}`, `${active.id}-${label}.${fileFormat}`);
        }
        catch (caught) {
            setError(caught.message || "Unable to download this report");
        }
        finally {
            setBusy("");
        }
    };
    return (
        <div className={styles.section}>
            <PageHead eyebrow="Management reporting" title="Reports centre" subtitle="Each report uses the academic year and term selected above. PDF and CSV are prepared for this download and are not kept on the server.">
                <button type="button" className={styles.btn} onClick={() => download("pdf")} disabled={!active || busy !== ""}>
                    {busy === "pdf" ? "Preparing PDF…" : "Download PDF"}
                </button>
                <button type="button" className={styles.btnGhost} onClick={() => download("csv")} disabled={!active || busy !== ""}>
                    {busy === "csv" ? "Preparing CSV…" : "Download CSV"}
                </button>
            </PageHead>
            {error ? <p className={styles.note}>{error}</p> : null}
            <div className={styles.reportLayout}>
                <Card>
                    <CardHead title="Available reports" subtitle="Academic and financial" />
                    {reports.map((report) => (
                        <button key={report.id} type="button" className={report.id === active?.id ? styles.reportItemActive : styles.reportItem} onClick={() => setActiveId(report.id)}>
                            <b>{report.title}</b>
                            <small>{report.group} · {report.description}</small>
                        </button>
                    ))}
                </Card>
                <Card>
                    <CardHead title={active?.title || "Report"} subtitle={active?.description} />
                    {!active || body.length === 0 ? <Empty>This report has no rows for the selected filter.</Empty> : (
                        <Table head={head}>
                            {body.map((row, index) => (
                                <tr key={`${active.id}-${index}`}>
                                    {row.map((cell, cellIndex) => (
                                        <td key={`${active.id}-${index}-${cellIndex}`}>{cellIndex === 0 ? <b>{cell}</b> : cell}</td>
                                    ))}
                                </tr>
                            ))}
                        </Table>
                    )}
                </Card>
            </div>
        </div>
    );
}
