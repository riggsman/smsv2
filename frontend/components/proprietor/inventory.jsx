import { useMemo } from "react";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { buildExpenditure, buildFinance, formatCount, formatMoney, formatPercent } from "./analytics";
import { Card, ExportButton, Kpi, KpiGrid, PageHead, Pill, Section, Table } from "./ui";

function stockStatus(item) {
    if ((item.quantity_on_hand || 0) <= 0)
        return { label: "Out of stock", tone: "bad" };
    if (item.quantity_on_hand <= item.minimum_stock)
        return { label: "Low stock", tone: "watch" };
    return { label: "In stock", tone: "good" };
}

export function InventoryView() {
    const { data, filters } = useProprietor();
    const finance = useMemo(() => buildFinance(data, filters), [data, filters]);
    const expenditure = useMemo(() => buildExpenditure(data, filters), [data, filters]);
    const yearLabel = filters.year === "all" ? "All years" : filters.year;
    const net = finance.collected - expenditure.purchaseTotal - expenditure.expenseTotal;
    const subtitle = expenditure.tracked
        ? "Approved purchases and operating costs for the selected year. Pending purchases are excluded from expenditure. Stock quantities are the current quantity on hand."
        : "Approved purchases, stock levels and operational bills are not on record for this school yet. Fee revenue below is from invoices.";
    return (
        <div className={styles.section}>
            <PageHead eyebrow="Resources and procurement" title="Inventory and expenditure" subtitle={subtitle}>
                <ExportButton label="Export expenditure" path="/exports/inventory" filename="expenditure.csv" query={{ academic_year: filters.year }} />
            </PageHead>
            <KpiGrid>
                <Kpi label="Inventory purchases" value={expenditure.tracked ? formatMoney(expenditure.purchaseTotal, true) : "—"} note={expenditure.tracked ? "Approved purchases, FCFA" : "No approved purchase records"} />
                <Kpi label="Inventory items" value={expenditure.tracked ? formatCount(expenditure.itemCount) : "—"} note={expenditure.tracked ? "Lines on the stock record" : "Stock is not tracked"} />
                <Kpi label="Low-stock items" value={expenditure.tracked ? formatCount(expenditure.lowStock) : "—"} note={expenditure.tracked ? "Above zero and at the minimum" : "No minimum-stock records"} />
                <Kpi label="Out of stock" value={expenditure.tracked ? formatCount(expenditure.outOfStock) : "—"} note={expenditure.tracked ? "Quantity on hand is zero" : "No stock records"} />
            </KpiGrid>
            <Section title="Stock on hand" subtitle="Current quantities. A receipt increases stock and an issue reduces it.">
                <Card>
                    {expenditure.items.length === 0 ? (
                        <div className={styles.empty}>No stock records for this school.</div>
                    ) : (
                        <Table head={["Item", "Category", "On hand", "Minimum", "Status"]}>
                            {expenditure.items.map((item) => {
                                const status = stockStatus(item);
                                return (
                                    <tr key={item.id}>
                                        <td><b>{item.name}</b></td>
                                        <td>{item.category}</td>
                                        <td>{formatCount(item.quantity_on_hand)} {item.unit}</td>
                                        <td>{formatCount(item.minimum_stock)}</td>
                                        <td><Pill tone={status.tone}>{status.label}</Pill></td>
                                    </tr>
                                );
                            })}
                        </Table>
                    )}
                </Card>
            </Section>
            <Section title="Expenditure by category" subtitle={expenditure.tracked ? `Approved purchases for ${yearLabel}.` : "These are the categories the proprietor dashboard will use once purchases are recorded."}>
                <Card>
                    <Table head={["Category", "Expenditure", "Share", "Review"]}>
                        {expenditure.byCategory.map((row) => (
                            <tr key={row.category}>
                                <td><b>{row.category}</b></td>
                                <td>{expenditure.tracked ? `${formatMoney(row.amount)} FCFA` : "—"}</td>
                                <td>{expenditure.tracked ? formatPercent(row.share, 1) : "—"}</td>
                                <td><Pill tone={expenditure.tracked ? (row.amount > 0 ? "good" : "info") : "info"}>{expenditure.tracked ? (row.amount > 0 ? "Recorded" : "No spend") : "Not tracked"}</Pill></td>
                            </tr>
                        ))}
                    </Table>
                </Card>
            </Section>
            <Section title="Other operational expenditure" subtitle={expenditure.tracked ? `Approved operating costs for ${yearLabel}.` : "Salaries, utilities and other operating costs are not in the ledger yet."}>
                <Card>
                    <Table head={["Expense category", "Amount", "Period", "Status"]}>
                        {expenditure.operations.map((row) => (
                            <tr key={row.category}>
                                <td><b>{row.category}</b></td>
                                <td>{expenditure.tracked ? `${formatMoney(row.amount)} FCFA` : "—"}</td>
                                <td>{yearLabel}</td>
                                <td><Pill tone={row.status === "Approved" ? "good" : "info"}>{expenditure.tracked ? row.status : "Not tracked"}</Pill></td>
                            </tr>
                        ))}
                    </Table>
                </Card>
            </Section>
            <Section title="Financial performance" subtitle={expenditure.tracked ? "Net operating position is cash collected minus approved inventory and operational expenditure. Outstanding fees are not included." : "Cash collected is shown separately from unpaid fees. Net position needs expenditure, which is not recorded."}>
                <Card>
                    <Table head={["Measure", "Amount", "Meaning"]}>
                        <tr>
                            <td><b>Revenue collected</b></td>
                            <td>{formatMoney(finance.collected)} FCFA</td>
                            <td>Cash recorded on invoices</td>
                        </tr>
                        <tr>
                            <td><b>Expected fees</b></td>
                            <td>{formatMoney(finance.expected)} FCFA</td>
                            <td>Invoiced amount, not cash</td>
                        </tr>
                        <tr>
                            <td><b>Outstanding fees</b></td>
                            <td>{formatMoney(finance.outstanding)} FCFA</td>
                            <td>Unpaid. Not available to spend.</td>
                        </tr>
                        <tr>
                            <td><b>Inventory expenditure</b></td>
                            <td>{expenditure.tracked ? `${formatMoney(expenditure.purchaseTotal)} FCFA` : "—"}</td>
                            <td>{expenditure.tracked ? "Approved purchases" : "Not tracked"}</td>
                        </tr>
                        <tr>
                            <td><b>Operational expenditure</b></td>
                            <td>{expenditure.tracked ? `${formatMoney(expenditure.expenseTotal)} FCFA` : "—"}</td>
                            <td>{expenditure.tracked ? "Approved operating costs" : "Not tracked"}</td>
                        </tr>
                        <tr>
                            <td><b>Net operating position</b></td>
                            <td>{expenditure.tracked ? `${formatMoney(net)} FCFA` : "—"}</td>
                            <td>{expenditure.tracked ? `Collected fees minus approved expenditure. Collection rate is ${formatPercent(finance.rate, 1)}.` : `Collected fees are ${formatMoney(finance.collected)} FCFA, but net cannot be calculated until expenditure exists. Collection rate is ${formatPercent(finance.rate, 1)}.`}</td>
                        </tr>
                    </Table>
                </Card>
            </Section>
        </div>
    );
}
