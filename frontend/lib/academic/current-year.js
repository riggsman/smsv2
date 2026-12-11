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

export async function readInstitutionAcademicYears() {
    try {
        const body = await api.get("/institution/academic-years");
        const years = Array.isArray(body?.academic_years)
            ? body.academic_years.map((year) => String(year).trim()).filter((year) => /^\d{4}-\d{4}$/.test(year))
            : [];
        const current = (body?.academic_year || "").trim();
        const academicYear = /^\d{4}-\d{4}$/.test(current) ? current : "";
        return {
            years: academicYear ? [academicYear] : [],
            catalog: years,
            academic_year: academicYear,
        };
    }
    catch {
        return { years: [], academic_year: "" };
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
