const UNIVERSITY_CODES = new Set(["UNIVERSITY", "HIGHER_EDUCATION"]);
/** Universities use semesters. Every other institution type uses terms 1, 2, and 3. */
export function isUniversityInstitution(code) {
    const normalized = (code ?? "").trim().toUpperCase().replace(/[\s-]+/g, "_");
    return UNIVERSITY_CODES.has(normalized);
}
/** Class, remark, and promotion level follow the platform institution type. */
export function classLevelForInstitution(code) {
    const normalized = (code ?? "").trim().toUpperCase().replace(/[\s-]+/g, "_");
    if (!normalized)
        return "";
    if (normalized === "PRIMARY")
        return "PRIMARY";
    if (UNIVERSITY_CODES.has(normalized))
        return "UNIVERSITY";
    return "SECONDARY";
}
export function periodNumbers(university) {
    return university ? [1, 2] : [1, 2, 3];
}
export function periodName(university, number) {
    return `${university ? "Semester" : "Term"} ${number}`;
}
