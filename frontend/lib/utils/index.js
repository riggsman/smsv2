export function cn(...classes) {
    return classes.filter(Boolean).join(" ");
}
export function formatDate(date, locale = "fr") {
    return new Date(date).toLocaleDateString(locale === "fr" ? "fr-FR" : "en-US", {
        year: "numeric",
        month: "short",
        day: "numeric",
    });
}
export function formatMoney(amount, currency = "XAF") {
    return new Intl.NumberFormat(localeCurrency, {
        style: "currency",
        currency,
        minimumFractionDigits: 0,
    }).format(amount);
}
const localeCurrency = "fr-CM";
export function buildClassDisplay(className, streamName) {
    return `${className}${streamName}`;
}
export function getRoleLabel(role, lang = "FR") {
    const labels = {
        SUPER_ADMIN: { FR: "Super Admin", EN: "Super Admin" },
        SCHOOL_ADMIN: { FR: "Admin École", EN: "School Admin" },
        PRINCIPAL: { FR: "Principal", EN: "Principal" },
        BURSAR: { FR: "Bursar / Économe", EN: "Bursar" },
        TEACHER: { FR: "Enseignant", EN: "Teacher" },
        STUDENT: { FR: "Élève", EN: "Student" },
        PARENT: { FR: "Parent", EN: "Parent" },
    };
    return labels[role]?.[lang] || role;
}
export function getStatusColor(status) {
    const colors = {
        ACTIVE: "bg-green-100 text-green-800",
        INACTIVE: "bg-gray-100 text-gray-800",
        DEACTIVATED: "bg-gray-100 text-gray-800",
        TRANSFERRED: "bg-blue-100 text-blue-800",
        GRADUATED: "bg-purple-100 text-purple-800",
        PENDING: "bg-yellow-100 text-yellow-800",
        CONFIRMED: "bg-green-100 text-green-800",
        FAILED: "bg-red-100 text-red-800",
        MISMATCH: "bg-orange-100 text-orange-800",
        REVERSED: "bg-red-100 text-red-800",
        UNPAID: "bg-red-100 text-red-800",
        PARTIAL: "bg-yellow-100 text-yellow-800",
        PAID: "bg-green-100 text-green-800",
        DRAFT: "bg-gray-100 text-gray-800",
        PUBLISHED: "bg-blue-100 text-blue-800",
    };
    return colors[status] || "bg-gray-100 text-gray-800";
}
