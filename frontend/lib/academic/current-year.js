import { api } from "@/lib/api/client";

export async function readInstitutionAcademicYear() {
    try {
        const body = await api.get("/institution/academic-year");
        const year = (body?.academic_year || "").trim();
        return /^\d{4}-\d{4}$/.test(year) ? year : "";
    }
    catch {
        return "";
    }
}

export function followingAcademicYear(year) {
    const match = /^(\d{4})-(\d{4})$/.exec(year || "");
    if (!match)
        return "";
    const start = Number(match[1]) + 1;
    return `${start}-${start + 1}`;
}

export function yearsWithConfigured(listed, configured) {
    const years = [...listed];
    if (configured && !years.includes(configured))
        years.unshift(configured);
    return years;
}
