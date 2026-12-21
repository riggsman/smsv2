export const PORTAL_ROLES = ["PRINCIPAL", "VICE_PRINCIPAL", "BURSAR", "TEACHER"];
export const FAMILY_ROLES = ["STUDENT", "PARENT"];
const DEFINITIONS = {
    PRINCIPAL: {
        short: "Principal",
        subtitle: "Your school-wide leadership and performance overview.",
        banner: "Principal portal. Figures come from this school's records. Outstanding fees are unpaid invoices, not cash on hand.",
        links: [
            { section: "dashboard", label: "Dashboard", group: "SCHOOL LEADERSHIP", feature: "dashboard" },
            { section: "students", label: "Students & Admissions", group: "SCHOOL LEADERSHIP", feature: "students" },
            { section: "academics", label: "Academic Performance", group: "SCHOOL LEADERSHIP", feature: "academic_management" },
            { section: "staff", label: "Staff Management", group: "SCHOOL LEADERSHIP", feature: "staff" },
            { section: "attendance", label: "Attendance & Discipline", group: "OVERSIGHT & ADMINISTRATION", feature: "attendance" },
            { section: "finance", label: "Financial Overview", group: "OVERSIGHT & ADMINISTRATION", feature: "finance" },
            { section: "reports", label: "School Reports", group: "OVERSIGHT & ADMINISTRATION", feature: "reporting" },
            { section: "operations", label: "School Operations", group: "OVERSIGHT & ADMINISTRATION", feature: "academic_management" },
            { section: "timetable", label: "School Timetable", group: "OVERSIGHT & ADMINISTRATION", feature: "timetable" },
            { section: "documents", label: "Documents", href: "/documents", group: "OVERSIGHT & ADMINISTRATION", feature: "students" },
            { section: "applications", label: "Admission applications", href: "/admission/applications", group: "SCHOOL LEADERSHIP", feature: "students" },
            { section: "library", label: "Library", href: "/library", group: "OVERSIGHT & ADMINISTRATION", feature: "library" },
            { section: "fees", label: "Invoices & discounts", href: "/fees/invoices", group: "OVERSIGHT & ADMINISTRATION", feature: "finance" },
        ],
        extras: [
            { prefix: "/admission", feature: "students" },
            { prefix: "/documents", feature: "students" },
            { prefix: "/principal/approvals", feature: "academic_management" },
            { prefix: "/academics/term-locks", feature: "academic_management" },
            { prefix: "/attendance", feature: "attendance" },
            { prefix: "/fees/structures", feature: "finance" },
            { prefix: "/fees/invoices", feature: "finance" },
            { prefix: "/timetable/schedule", feature: "timetable" },
        ],
    },
    VICE_PRINCIPAL: {
        short: "Vice Principal",
        subtitle: "Monitor academic delivery, attendance, discipline and daily school activities.",
        banner: "Vice Principal portal. Finance, fee collection and institution settings stay outside this role.",
        links: [
            { section: "dashboard", label: "Dashboard", group: "ACADEMIC SUPERVISION", feature: "dashboard" },
            { section: "students", label: "Student Affairs", group: "ACADEMIC SUPERVISION", feature: "students" },
            { section: "academics", label: "Academic Monitoring", group: "ACADEMIC SUPERVISION", feature: "academic_management" },
            { section: "staff", label: "Staff & Teaching", group: "ACADEMIC SUPERVISION", feature: "staff" },
            { section: "attendance", label: "Attendance & Discipline", group: "SCHOOL COORDINATION", feature: "attendance" },
            { section: "timetable", label: "Timetable & Classes", group: "SCHOOL COORDINATION", feature: "timetable" },
            { section: "reports", label: "Operational Reports", group: "SCHOOL COORDINATION", feature: "reporting" },
            { section: "documents", label: "Documents", href: "/documents", group: "SCHOOL COORDINATION", feature: "students" },
            { section: "applications", label: "Admission applications", href: "/admission/applications", group: "ACADEMIC SUPERVISION", feature: "students" },
            { section: "library", label: "Library", href: "/library", group: "SCHOOL COORDINATION", feature: "library" },
        ],
        extras: [
            { prefix: "/admission/applications", feature: "students" },
            { prefix: "/library", feature: "library" },
            { prefix: "/attendance", feature: "attendance" },
            { prefix: "/timetable/schedule", feature: "timetable" },
            { prefix: "/documents", feature: "students" },
        ],
    },
    BURSAR: {
        short: "Bursar",
        subtitle: "Manage school fees, receipts, collections and financial accountability.",
        banner: "Bursar portal. Academic results, staff records and attendance registers stay outside this role.",
        links: [
            { section: "dashboard", label: "Dashboard", group: "FINANCE WORKSPACE", feature: "dashboard" },
            { section: "finance", label: "Financial Overview", group: "FINANCE WORKSPACE", feature: "finance" },
            { section: "payments", label: "Payments & Receipts", group: "FINANCE WORKSPACE", feature: "finance" },
            { section: "students", label: "Student Fee Accounts", group: "FINANCE WORKSPACE", feature: "finance" },
            { section: "reports", label: "Financial Reports", group: "FINANCE ADMINISTRATION", feature: "reporting" },
            { section: "operations", label: "Finance Operations", group: "FINANCE ADMINISTRATION", feature: "finance" },
            { section: "fees", label: "Invoices & discounts", href: "/fees/invoices", group: "FINANCE WORKSPACE", feature: "finance" },
        ],
        extras: [
            { prefix: "/fees/cash-payments", feature: "finance" },
            { prefix: "/fees/invoices", feature: "finance" },
            { prefix: "/fees/structures", feature: "finance" },
        ],
    },
    TEACHER: {
        short: "Teaching Staff",
        subtitle: "Your classes, attendance, lessons and academic responsibilities.",
        banner: "Teaching portal. Only your assigned classes, timetable, attendance and assessments are shown.",
        links: [
            { section: "dashboard", label: "My Dashboard", group: "MY WORKSPACE", feature: "dashboard" },
            { section: "classes", label: "My Classes & Students", group: "MY WORKSPACE", feature: "academic_management" },
            { section: "timetable", label: "My Timetable", group: "MY WORKSPACE", feature: "timetable" },
            { section: "attendance", label: "Class Attendance", group: "TEACHING & ASSESSMENT", feature: "attendance" },
            { section: "marks", label: "Assessments & Results", group: "TEACHING & ASSESSMENT", feature: "academic_management" },
            { section: "notes", label: "Class notes", group: "TEACHING & ASSESSMENT", feature: "teacher_notes" },
            { section: "assignments", label: "Assignments", group: "TEACHING & ASSESSMENT", feature: "assignments" },
            { section: "documents", label: "Report cards & transcripts", href: "/documents", group: "TEACHING & ASSESSMENT", feature: "transcripts" },
        ],
        extras: [
            { prefix: "/teacher/marks", feature: "academic_management" },
            { prefix: "/attendance", feature: "attendance" },
            { prefix: "/timetable/personal", feature: "timetable" },
            { prefix: "/documents", feature: "transcripts" },
        ],
    },
    STUDENT: {
        short: "Student",
        subtitle: "Your class, attendance, timetable and published results.",
        banner: "Student portal. You only see your own class, attendance and results that the school has published.",
        links: [
            { section: "dashboard", label: "Dashboard", group: "MY WORKSPACE", feature: "dashboard" },
            { section: "profile", label: "My Profile", group: "MY WORKSPACE", feature: "dashboard" },
            { section: "subjects", label: "My Subjects", group: "ACADEMICS", feature: "academic_management" },
            { section: "courses", label: "Course registration", href: "/university/enrollments", group: "ACADEMICS", feature: "academic_management" },
            { section: "timetable", label: "My Timetable", group: "ACADEMICS", feature: "timetable" },
            { section: "results", label: "My Results", group: "ACADEMICS", feature: "academic_management" },
            { section: "cards", label: "Report Cards", group: "ACADEMICS", feature: "academic_management" },
            { section: "notes", label: "Class notes", group: "ACADEMICS", feature: "teacher_notes" },
            { section: "assignments", label: "Assignments", group: "ACADEMICS", feature: "assignments" },
            { section: "attendance", label: "My Attendance", group: "SCHOOL LIFE", feature: "attendance" },
            { section: "library", label: "Library", group: "SCHOOL LIFE", feature: "library" },
        ],
        extras: [
            { prefix: "/student/performance", feature: "academic_management" },
            { prefix: "/university/enrollments", feature: "academic_management" },
        ],
    },
    PARENT: {
        short: "Parent",
        subtitle: "Your children's class, attendance, results and fees.",
        banner: "Parent portal. Each child must be linked to this account. Unpublished results stay hidden.",
        links: [
            { section: "dashboard", label: "Dashboard", group: "OVERVIEW", feature: "dashboard" },
            { section: "children", label: "My Children", group: "MY CHILDREN", feature: "dashboard" },
            { section: "results", label: "Results", group: "ACADEMICS", feature: "academic_management" },
            { section: "cards", label: "Report Cards", group: "ACADEMICS", feature: "academic_management" },
            { section: "assignments", label: "Assignments", group: "ACADEMICS", feature: "assignments" },
            { section: "library", label: "Library", group: "ACADEMICS", feature: "library" },
            { section: "attendance", label: "Attendance", group: "ACADEMICS", feature: "attendance" },
            { section: "timetable", label: "Timetable", group: "ACADEMICS", feature: "timetable" },
            { section: "fees", label: "School Fees", group: "FINANCE", feature: "finance" },
            { section: "payments", label: "Payments", group: "FINANCE", feature: "finance" },
        ],
        extras: [{ prefix: "/parent", feature: "dashboard" }],
    },
};
export function isPortalRole(role) {
    return PORTAL_ROLES.includes(role);
}
export function isFamilyRole(role) {
    return FAMILY_ROLES.includes(role);
}
export function portalDefinition(role) {
    return DEFINITIONS[role];
}
export function portalLinks(role) {
    return DEFINITIONS[role].links.map((link) => ({
        ...link,
        href: link.href ?? (link.section === "dashboard" ? "/portal" : `/portal/${link.section}`),
    }));
}
export function portalHome(role) {
    if (role === "PROPRIETOR")
        return "/proprietor";
    if (role === "LIBRARIAN")
        return "/library";
    if (isPortalRole(role) || isFamilyRole(role))
        return "/portal";
    return "/dashboard";
}
function featureEnabled(feature, features) {
    if (!features)
        return true;
    return features.includes(feature);
}
export function portalAllowsPath(role, pathname, features) {
    if (!isPortalRole(role) && !isFamilyRole(role))
        return false;
    if (pathname === "/subscription" || pathname.startsWith("/subscription/"))
        return true;
    if (pathname === "/profile") // every user's own profile and language
        return true;
    const links = portalLinks(role);
    const section = pathname === "/portal" ? "dashboard" : pathname.startsWith("/portal/") ? pathname.split("/")[2] : null;
    if (section) {
        const link = links.find((item) => item.section === section);
        if (!link)
            return false;
        return featureEnabled(link.feature, features);
    }
    const extra = DEFINITIONS[role].extras.find((item) => pathname === item.prefix || pathname.startsWith(`${item.prefix}/`));
    if (!extra)
        return false;
    return featureEnabled(extra.feature, features);
}
export function roleLabel(role) {
    if (role === "PROPRIETOR")
        return "PROPRIETOR";
    if (isPortalRole(role) || isFamilyRole(role))
        return DEFINITIONS[role].short.toUpperCase();
    return null;
}
