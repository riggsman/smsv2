import { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { useI18n } from "@/components/providers/i18n-provider";

export const PAGE_SIZES = [10, 15, 20, 25, 50];

/** Client-side paging over an array. Returns the rows of the current page and the controls' state. */
export function usePagination(items, initialSize = 10) {
    const rows = items || [];
    const [page, setPage] = useState(1);
    const [pageSize, setPageSizeState] = useState(initialSize);
    const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));

    // Keep the page valid when the list shrinks (filtering, deletions, reloads).
    useEffect(() => {
        if (page > pageCount)
            setPage(pageCount);
    }, [page, pageCount]);

    const current = Math.min(page, pageCount);
    const pageItems = useMemo(
        () => rows.slice((current - 1) * pageSize, current * pageSize),
        [rows, current, pageSize],
    );
    const setPageSize = (size) => {
        setPageSizeState(Number(size));
        setPage(1);
    };
    return { pageItems, page: current, setPage, pageSize, setPageSize, pageCount, total: rows.length };
}

/** Page numbers to show: first, last, and a window around the current page, with gaps as null. */
function pageNumbers(page, pageCount) {
    const wanted = new Set([1, pageCount, page - 1, page, page + 1]);
    const list = [...wanted].filter((n) => n >= 1 && n <= pageCount).sort((a, b) => a - b);
    const result = [];
    list.forEach((n, index) => {
        if (index > 0 && n - list[index - 1] > 1)
            result.push(null);
        result.push(n);
    });
    return result;
}

export function Pagination({ page, pageSize, pageCount, total, setPage, setPageSize, sizes = PAGE_SIZES }) {
    const { tr } = useI18n();
    const first = total === 0 ? 0 : (page - 1) * pageSize + 1;
    const last = Math.min(total, page * pageSize);
    const button = "inline-flex h-8 min-w-8 items-center justify-center rounded-md border px-2 text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-40";
    return (
        <nav className="flex flex-wrap items-center justify-between gap-3 px-1 py-3 text-sm text-slate-600" aria-label={tr("Pagination")}>
            <label className="flex items-center gap-2">
                <span>{tr("Rows per page")}</span>
                <select
                    value={pageSize}
                    onChange={(event) => setPageSize(event.target.value)}
                    className="h-8 rounded-md border border-slate-300 bg-white px-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500/30"
                >
                    {sizes.map((size) => <option key={size} value={size}>{size}</option>)}
                </select>
            </label>
            <span>{first}–{last} {tr("of")} {total}</span>
            <div className="flex items-center gap-1">
                <button
                    type="button"
                    className={`${button} border-slate-300 bg-white hover:bg-slate-50`}
                    disabled={page <= 1}
                    onClick={() => setPage(page - 1)}
                    aria-label={tr("Previous page")}
                >
                    <ChevronLeft className="h-4 w-4" aria-hidden="true" />
                </button>
                {pageNumbers(page, pageCount).map((n, index) => n === null
                    ? <span key={`gap-${index}`} className="px-1 text-slate-400">…</span>
                    : (
                        <button
                            key={n}
                            type="button"
                            onClick={() => setPage(n)}
                            aria-current={n === page ? "page" : undefined}
                            className={`${button} ${n === page ? "border-indigo-600 bg-indigo-600 font-semibold text-white" : "border-slate-300 bg-white hover:bg-slate-50"}`}
                        >
                            {n}
                        </button>
                    ))}
                <button
                    type="button"
                    className={`${button} border-slate-300 bg-white hover:bg-slate-50`}
                    disabled={page >= pageCount}
                    onClick={() => setPage(page + 1)}
                    aria-label={tr("Next page")}
                >
                    <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </button>
            </div>
        </nav>
    );
}
