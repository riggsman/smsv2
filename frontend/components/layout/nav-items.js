import { isFamilyRole, isPortalRole, portalLinks } from "@/lib/access/role-portals";
import { isUniversityInstitution } from "@/lib/academic/period";
import { Bell, BookOpen, Building2, Calendar, ClipboardCheck, ClipboardList, Clock, CreditCard, DatabaseBackup, FileText, Languages, LayoutDashboard, Layers, Lock, MailPlus, Package, Pencil, Receipt, Settings2, ShieldAlert, ShieldCheck, Tags, TrendingUp, UserRound, Users, UsersRound, Wallet, } from "lucide-react";
export const navItems = [
    { key: "dashboard", label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, feature: "dashboard", group: "OVERVIEW" },
    { key: "institution-profile", label: "Institution Profile", href: "/institution/profile", icon: Building2, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "institution-features", label: "Features", href: "/institution/features", icon: Layers, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "institution-roles", label: "Roles & Permissions", href: "/institution/roles", icon: ShieldCheck, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "institution-permissions", label: "Permission Policies", href: "/institution/permissions", icon: ShieldAlert, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "institution-settings", label: "Configuration", href: "/institution/settings", icon: Settings2, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "institution-members", label: "Members", href: "/institution/memberships", icon: UsersRound, feature: "administration", group: "INSTITUTION SETUP" },
    { key: "students", label: "Students", href: "/admission", icon: Users, feature: "students", group: "PEOPLE" },
    { key: "admission-applications", label: "Applications", href: "/admission/applications", icon: ClipboardList, feature: "students", group: "PEOPLE" },
    { key: "teachers", label: "Teachers", href: "/teachers", icon: UserRound, feature: "staff", group: "PEOPLE" },
    { key: "classes", label: "Classes", href: "/academic", icon: Building2, feature: "academic_management", group: "ACADEMIC OPERATIONS" },
    { key: "grades", label: "Grades", href: "/academics", icon: BookOpen, feature: "academic_management", group: "ACADEMIC OPERATIONS" },
    { key: "attendance", label: "Attendance", href: "/attendance", icon: Clock, feature: "attendance", group: "ACADEMIC OPERATIONS" },
    { key: "timetable", label: "Timetable", href: "/timetable/personal", icon: Calendar, feature: "timetable", group: "ACADEMIC OPERATIONS" },
    { key: "teacher-marks", label: "Mark Registration", href: "/teacher/marks", icon: Pencil, feature: "academic_management", group: "TEACHING & EVALUATION" },
    { key: "university-courses", label: "Courses & Offerings", href: "/university/courses", icon: Layers, feature: "academic_management", group: "ACADEMIC OPERATIONS" },
    { key: "results-approval", label: "Results Approval", href: "/university/results-approval", icon: ClipboardCheck, feature: "academic_management", group: "TEACHING & EVALUATION" },
    { key: "principal-approvals", label: "Mark Approvals", href: "/principal/approvals", icon: ClipboardCheck, feature: "academic_management", group: "TEACHING & EVALUATION" },
    { key: "term-locks", label: "Term Locks", href: "/academics/term-locks", icon: Lock, feature: "academic_management", group: "TEACHING & EVALUATION" },
    { key: "fees", label: "Invoices", href: "/fees/invoices", icon: CreditCard, feature: "finance", group: "INSTITUTION SERVICES" },
    { key: "fee-structures", label: "Fee Structures", href: "/fees/structures", icon: Receipt, feature: "finance", group: "INSTITUTION SERVICES" },
    { key: "fees-cash-payments", label: "Cash Payments", href: "/fees/cash-payments", icon: Wallet, feature: "finance", group: "INSTITUTION SERVICES" },
    { key: "subscription", label: "Subscription", href: "/subscription", icon: CreditCard, feature: "administration", group: "INSTITUTION SERVICES" },
    { key: "promotion", label: "Promotion", href: "/promotion", icon: TrendingUp, feature: "academic_management", group: "INSTITUTION SERVICES" },
    { key: "transcripts", label: "Transcripts", href: "/transcripts", icon: FileText, feature: "transcripts", group: "INSTITUTION SERVICES" },
    { key: "documents", label: "Documents", href: "/documents", icon: FileText, feature: "students", group: "INSTITUTION SERVICES" },
    { key: "library", label: "Library", href: "/library", icon: BookOpen, feature: "library", group: "INSTITUTION SERVICES" },
    { key: "student-performance", label: "My Performance", href: "/student/performance", icon: FileText, feature: "transcripts", group: "PERSONAL" },
    { key: "reports", label: "Reports", href: "/reports", icon: FileText, feature: "reporting", group: "ADMINISTRATION" },
    { key: "audit", label: "Audit", href: "/audit", icon: ShieldAlert, feature: "administration", group: "ADMINISTRATION" },
];
export const platformNavItems = [
    { key: "platform-dashboard", label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, feature: "platform_administration", group: "PLATFORM OVERVIEW" },
    { key: "platform-schools", label: "Institutions / Tenants", href: "/platform/schools", icon: Building2, feature: "platform_administration", group: "TENANT OPERATIONS" },
    { key: "platform-features", label: "Features", href: "/platform/features", icon: Layers, feature: "platform_administration", group: "TENANT OPERATIONS" },
    { key: "platform-timetables", label: "Timetables", href: "/platform/timetables", icon: Calendar, feature: "platform_administration", group: "TENANT OPERATIONS" },
    { key: "platform-invitations", label: "Invitations", href: "/platform/invitations", icon: MailPlus, feature: "platform_administration", group: "TENANT OPERATIONS" },
    { key: "platform-academic-calendar", label: "Academic Calendar", href: "/platform/academic-calendar", icon: Calendar, feature: "platform_administration", group: "TENANT OPERATIONS" },
    { key: "platform-institution-types", label: "Institution Types", href: "/platform/institution-types", icon: Tags, feature: "platform_administration", group: "PLATFORM GOVERNANCE" },
    { key: "platform-class-sections", label: "Class sections", href: "/platform/class-sections", icon: Languages, feature: "platform_administration", group: "PLATFORM GOVERNANCE" },
    { key: "platform-class-forms", label: "Class forms", href: "/platform/class-forms", icon: BookOpen, feature: "platform_administration", group: "PLATFORM GOVERNANCE" },
    { key: "platform-modules", label: "Module Catalogue", href: "/platform/modules", icon: Layers, feature: "platform_administration", group: "PLATFORM GOVERNANCE" },
    { key: "platform-permissions", label: "Permission Policies", href: "/platform/permissions", icon: ShieldAlert, feature: "platform_administration", group: "PLATFORM GOVERNANCE" },
    { key: "platform-roles", label: "Platform Roles", href: "/platform/roles", icon: ShieldCheck, feature: "platform_administration", group: "IDENTITY & SECURITY" },
    { key: "platform-authorization", label: "Authorization Inspector", href: "/platform/authorization", icon: ShieldAlert, feature: "platform_administration", group: "IDENTITY & SECURITY" },
    { key: "platform-notifications", label: "Notifications", href: "/platform/notifications", icon: Bell, feature: "platform_administration", group: "OBSERVABILITY" },
    { key: "platform-configuration", label: "Platform Settings", href: "/platform/configuration", icon: Settings2, feature: "platform_administration", group: "SYSTEM" },
    { key: "platform-subscriptions", label: "Subscriptions & Plans", href: "/platform/subscriptions", icon: CreditCard, feature: "platform_administration", group: "SYSTEM" },
    { key: "platform-backups", label: "Database backups", href: "/platform/backups", icon: DatabaseBackup, feature: "platform_administration", group: "SYSTEM" },
];
export const proprietorNavItems = [
    { key: "proprietor-overview", label: "Executive overview", href: "/proprietor", icon: LayoutDashboard, feature: "dashboard", group: "WORKSPACE" },
    { key: "proprietor-students", label: "Students", href: "/proprietor/students", icon: Users, feature: "students", group: "WORKSPACE" },
    { key: "proprietor-staff", label: "Staff directory", href: "/proprietor/staff", icon: UserRound, feature: "staff", group: "WORKSPACE" },
    { key: "proprietor-admissions", label: "Admissions", href: "/proprietor/admissions", icon: MailPlus, feature: "admissions", group: "WORKSPACE" },
    { key: "proprietor-classes", label: "Classes", href: "/proprietor/classes", icon: Building2, feature: "academic_management", group: "WORKSPACE" },
    { key: "proprietor-academics", label: "Academic performance", href: "/proprietor/academics", icon: BookOpen, feature: "academic_management", group: "ACADEMIC" },
    { key: "proprietor-finance", label: "Finance", href: "/proprietor/finance", icon: Wallet, feature: "finance", group: "MANAGEMENT" },
    { key: "proprietor-inventory", label: "Inventory & expenditure", href: "/proprietor/inventory", icon: Package, feature: "finance", group: "MANAGEMENT" },
    { key: "proprietor-reports", label: "Reports", href: "/proprietor/reports", icon: FileText, feature: "reporting", group: "MANAGEMENT" },
    { key: "proprietor-alerts", label: "Management alerts", href: "/proprietor/alerts", icon: ShieldAlert, feature: "dashboard", group: "MANAGEMENT" },
    { key: "proprietor-audit", label: "Audit logs", href: "/proprietor/audit", icon: ClipboardList, feature: "reporting", group: "GOVERNANCE" },
    { key: "proprietor-settings", label: "Settings", href: "/proprietor/settings", icon: Settings2, feature: "dashboard", group: "GOVERNANCE" },
];
const portalIcons = {
    dashboard: LayoutDashboard,
    students: Users,
    academics: BookOpen,
    staff: UserRound,
    attendance: Clock,
    finance: Wallet,
    payments: Receipt,
    reports: FileText,
    operations: Settings2,
    timetable: Calendar,
    classes: Users,
    marks: Pencil,
    profile: UserRound,
    subjects: BookOpen,
    results: TrendingUp,
    cards: FileText,
    notes: FileText,
    courses: BookOpen,
    children: Users,
    fees: Wallet,
    documents: FileText,
    applications: ClipboardList,
    assignments: ClipboardCheck,
    library: BookOpen,
};
const CHAIN_ROLES = ["HEAD_OF_DEPARTMENT", "FACULTY_DEAN", "EXAMINATION_OFFICER", "ACADEMIC_BOARD_SENATE"];
const UNIVERSITY_COURSE_ROLES = ["SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN", "REGISTRAR", ...CHAIN_ROLES, "LECTURER"];
const RESULTS_APPROVAL_ROLES = ["SCHOOL_ADMIN", "PRINCIPAL", "INSTITUTION_ADMIN", ...CHAIN_ROLES, "LECTURER"];
export function portalNavItems(role) {
    if (!isPortalRole(role) && !isFamilyRole(role))
        return [];
    return portalLinks(role).map((link) => ({
        key: `portal-${role.toLowerCase()}-${link.section}`,
        label: link.label,
        href: link.href,
        // A section without its own icon still renders (an undefined icon crashes the menu).
        icon: portalIcons[link.section] ?? LayoutDashboard,
        feature: link.feature,
        group: link.group,
    }));
}
export function isNavActive(pathname, href) {
    if (href === "/dashboard" || href === "/proprietor" || href === "/portal")
        return pathname === href;
    return pathname === href || pathname.startsWith(`${href}/`);
}
export function getNavItems(userType, role, availableFeatures, navigation, institutionType) {
    // Proprietor and staff portals use a fixed menu for that role.
    // Server navigation is not merged in, so a role cannot be shown another role's modules.
    if (role === "PROPRIETOR" || isPortalRole(role) || isFamilyRole(role)) {
        let items = role === "PROPRIETOR" ? proprietorNavItems : portalNavItems(role);
        if (availableFeatures) {
            const enabled = new Set(availableFeatures);
            items = items.filter((item) => item.key === "subscription" || enabled.has(item.feature));
        }
        if (role === "STUDENT" && !isUniversityInstitution(institutionType))
            items = items.filter((item) => item.section !== "courses" && !String(item.href || "").startsWith("/university/enrollments"));
        return items;
    }
    let items = platformNavItems;
    if (userType !== "PLATFORM") {
        const canManageInstitution = role === "SCHOOL_ADMIN" || role === "PRINCIPAL";
        const university = isUniversityInstitution(institutionType);
        const restricted = new Set([
            "institution-features",
            "institution-roles",
            "institution-permissions",
            "institution-settings",
            "institution-members",
        ]);
        items = navItems.filter((item) => {
            if (item.key === "subscription")
                return role !== "STUDENT" && role !== "PARENT";
            if (item.key === "term-locks")
                return role === "PRINCIPAL" || role === "SCHOOL_ADMIN";
            if (item.key === "fee-structures")
                return ["SCHOOL_ADMIN", "PRINCIPAL", "BURSAR"].includes(role ?? "");
            if (item.key === "fees-cash-payments")
                return role === "BURSAR";
            if (item.key === "student-performance")
                return role === "STUDENT";
            if (role === "LIBRARIAN")
                return item.key === "library";
            if (item.key === "library")
                return ["SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN"].includes(role ?? "");
            if (item.key === "admission-applications")
                return ["SCHOOL_ADMIN", "PRINCIPAL", "VICE_PRINCIPAL", "INSTITUTION_ADMIN", "REGISTRAR"].includes(role ?? "");
            if (item.key === "teacher-marks")
                return role === "TEACHER";
            if (item.key === "university-courses")
                return university && UNIVERSITY_COURSE_ROLES.includes(role ?? "");
            if (item.key === "results-approval")
                return university && RESULTS_APPROVAL_ROLES.includes(role ?? "");
            // A university approves marks through the results approval chain instead.
            if (item.key === "principal-approvals")
                return !university && (role === "PRINCIPAL" || role === "SCHOOL_ADMIN" || role === "INSTITUTION_ADMIN");
            return !restricted.has(item.key) || canManageInstitution;
        });
    }
    if (availableFeatures) {
        const enabled = new Set(availableFeatures);
        items = items.filter((item) => item.key === "subscription" || enabled.has(item.feature));
    }
    if (navigation && navigation.length > 0) {
        const byKey = new Map();
        const byHref = new Map();
        for (const entry of navigation) {
            if (typeof entry.key === "string" && entry.key) {
                byKey.set(entry.key, entry);
            }
            if (typeof entry.href === "string" && entry.href) {
                byHref.set(entry.href, entry);
            }
        }
        const resolved = [];
        const locallyManagedKeys = new Set([
            "subscription",
            "fee-structures",
            "term-locks",
            "platform-notifications",
            "platform-subscriptions",
            "platform-timetables",
            "platform-features",
            "platform-backups",
            "admission-applications",
            "library",
            "university-courses",
            "results-approval",
        ]);
        const locallyManaged = items.filter((item) => locallyManagedKeys.has(item.key) &&
            !byKey.has(item.key) &&
            !byHref.has(item.href));
        items.forEach((item, index) => {
            const entry = byKey.get(item.key) || byHref.get(item.href);
            if (!entry)
                return;
            const label = typeof entry.label === "string" && entry.label.trim()
                ? entry.label
                : item.label;
            const href = typeof entry.href === "string" && entry.href
                ? entry.href
                : item.href;
            const order = typeof entry.order === "number" ? entry.order : index;
            resolved.push({ ...item, label, href, order });
        });
        locallyManaged.forEach((item, index) => {
            resolved.push({
                ...item,
                order: Number.MAX_SAFE_INTEGER - locallyManaged.length + index,
            });
        });
        if (resolved.length > 0) {
            resolved.sort((a, b) => a.order - b.order || a.label.localeCompare(b.label));
            items = resolved.map(({ order: _order, ...item }) => item);
        }
    }
    if (userType !== "PLATFORM" && (role === "SCHOOL_ADMIN" || role === "INSTITUTION_ADMIN")) {
        items = items.map((item) => item.key === "timetable"
            ? { ...item, href: "/timetable/schedule", label: "Timetable schedule" }
            : item);
    }
    return items;
}
