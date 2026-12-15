import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, Building2, CheckCircle2, ChevronRight, Globe, GraduationCap, History, Layers, Loader2, MessageSquare, RefreshCw, RotateCcw, Save, Search, ShieldCheck, SlidersHorizontal, Wrench, } from "lucide-react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { LogoUploader } from "@/components/branding/logo-uploader";
import { useBranding } from "@/lib/branding";
import { PlatformNumberingCard } from "@/components/numbering/platform-numbering";
import { confirmDialog } from "@/lib/dialog";
import { NotificationRecipientsCard } from "@/components/platform/notification-recipients-card";
const MONTHS = [
    "Janvier|January",
    "Février|February",
    "Mars|March",
    "Avril|April",
    "Mai|May",
    "Juin|June",
    "Juillet|July",
    "Août|August",
    "Septembre|September",
    "Octobre|October",
    "Novembre|November",
    "Décembre|December",
].map((month, index) => {
    const [fr, en] = month.split("|");
    return { value: String(index + 1), label: { fr, en } };
});
const SECTIONS = [
    {
        id: "general",
        label: { fr: "Général", en: "General" },
        description: {
            fr: "Identité de la plateforme, localisation et formats par défaut.",
            en: "Platform identity, localization and default formats.",
        },
        icon: Globe,
        fields: [
            {
                key: "platform_name",
                label: { fr: "Nom de la plateforme", en: "Platform name" },
                description: {
                    fr: "Nom visible par les administrateurs et utilisé dans les communications.",
                    en: "Name shown to administrators and used in communications.",
                },
                type: "text",
                required: true,
            },
            {
                key: "support_email",
                label: { fr: "Email de support", en: "Support email" },
                description: {
                    fr: "Contact principal pour les demandes des administrateurs d'école.",
                    en: "Primary contact for tenant administrator requests.",
                },
                type: "email",
                required: true,
            },
            {
                key: "support_phone",
                label: { fr: "Téléphone de support", en: "Support phone" },
                description: {
                    fr: "Numéro affiché lorsque l'accès à un établissement est bloqué.",
                    en: "Number shown when access to an institution is blocked.",
                },
                type: "text",
                required: true,
            },
            {
                key: "default_language",
                label: { fr: "Langue par défaut", en: "Default language" },
                description: {
                    fr: "Langue proposée aux nouveaux établissements.",
                    en: "Language proposed to newly provisioned schools.",
                },
                type: "select",
                options: [
                    { value: "FR", label: { fr: "Français", en: "French" } },
                    { value: "EN", label: { fr: "Anglais", en: "English" } },
                ],
                required: true,
            },
            {
                key: "timezone",
                label: { fr: "Fuseau horaire", en: "Timezone" },
                description: {
                    fr: "Fuseau utilisé pour les horodatages de la plateforme.",
                    en: "Timezone used for platform timestamps.",
                },
                type: "select",
                options: [
                    { value: "Africa/Douala", label: { fr: "Afrique/Douala", en: "Africa/Douala" } },
                    { value: "Africa/Lagos", label: { fr: "Afrique/Lagos", en: "Africa/Lagos" } },
                    { value: "UTC", label: { fr: "UTC", en: "UTC" } },
                ],
                required: true,
            },
            {
                key: "currency",
                label: { fr: "Devise", en: "Currency" },
                description: {
                    fr: "Devise par défaut pour la configuration des frais.",
                    en: "Default currency for fee configuration.",
                },
                type: "select",
                options: [
                    { value: "XAF", label: { fr: "XAF — Franc CFA", en: "XAF — CFA franc" } },
                    { value: "EUR", label: { fr: "EUR — Euro", en: "EUR — Euro" } },
                    { value: "USD", label: { fr: "USD — Dollar", en: "USD — Dollar" } },
                ],
                required: true,
            },
            {
                key: "date_format",
                label: { fr: "Format de date", en: "Date format" },
                description: {
                    fr: "Format d'affichage des dates dans l'interface.",
                    en: "Date presentation format across the interface.",
                },
                type: "select",
                options: [
                    { value: "DD/MM/YYYY", label: { fr: "JJ/MM/AAAA", en: "DD/MM/YYYY" } },
                    { value: "MM/DD/YYYY", label: { fr: "MM/JJ/AAAA", en: "MM/DD/YYYY" } },
                    { value: "YYYY-MM-DD", label: { fr: "AAAA-MM-JJ", en: "YYYY-MM-DD" } },
                ],
                required: true,
            },
        ],
    },
    {
        id: "tenants",
        label: { fr: "Gestion des écoles", en: "Tenant management" },
        description: {
            fr: "Provisionnement, invitations et règles d'activation des établissements.",
            en: "School provisioning, invitations and activation rules.",
        },
        icon: Building2,
        fields: [
            {
                key: "invitation_expiry_days",
                label: { fr: "Expiration des invitations", en: "Invitation expiry" },
                description: {
                    fr: "Durée de validité d'une invitation envoyée à une école.",
                    en: "How long an invitation sent to a school remains valid.",
                },
                type: "number",
                min: 1,
                max: 90,
                suffix: { fr: "jours", en: "days" },
            },
            {
                key: "max_schools",
                label: { fr: "Nombre maximal d'écoles", en: "Maximum schools" },
                description: {
                    fr: "Plafond global des établissements. Utilisez 0 pour illimité.",
                    en: "Global school cap. Use 0 for unlimited.",
                },
                type: "number",
                min: 0,
                max: 100000,
                suffix: { fr: "0 = illimité", en: "0 = unlimited" },
            },
            {
                key: "allow_school_self_registration",
                label: { fr: "Demandes d'inscription publiques", en: "Public registration requests" },
                description: {
                    fr: "Autoriser les écoles à soumettre une demande depuis le site public.",
                    en: "Allow schools to submit a request from the public site.",
                },
                type: "toggle",
            },
            {
                key: "auto_activate_schools",
                label: { fr: "Activation automatique", en: "Automatic activation" },
                description: {
                    fr: "Activer les nouvelles écoles sans validation manuelle de la plateforme.",
                    en: "Activate new schools without manual platform approval.",
                },
                type: "toggle",
            },
            {
                key: "default_school_section",
                label: { fr: "Section linguistique par défaut", en: "Default school section" },
                description: {
                    fr: "Section attribuée aux nouveaux établissements.",
                    en: "Section assigned to newly created schools.",
                },
                type: "select",
                options: [
                    { value: "FR", label: { fr: "Francophone", en: "French" } },
                    { value: "EN", label: { fr: "Anglophone", en: "English" } },
                    { value: "BILINGUAL", label: { fr: "Bilingue", en: "Bilingual" } },
                ],
                required: true,
            },
        ],
    },
    {
        id: "modules",
        label: { fr: "Modules", en: "Modules" },
        description: {
            fr: "Disponibilité globale des modules actuellement développés.",
            en: "Global availability of currently developed modules.",
        },
        icon: Layers,
        fields: [
            {
                key: "module_academics",
                label: { fr: "Académique", en: "Academics" },
                description: {
                    fr: "Classes, matières, notes et bulletins.",
                    en: "Classes, subjects, grades and report cards.",
                },
                type: "toggle",
            },
            {
                key: "module_admission",
                label: { fr: "Admissions", en: "Admission" },
                description: {
                    fr: "Inscriptions et dossiers des élèves.",
                    en: "Student registration and admission records.",
                },
                type: "toggle",
            },
            {
                key: "module_attendance",
                label: { fr: "Présences et emplois du temps", en: "Attendance and timetable" },
                description: {
                    fr: "Présences des élèves et des enseignants, emplois du temps.",
                    en: "Student and teacher attendance, timetables.",
                },
                type: "toggle",
            },
            {
                key: "module_fees",
                label: { fr: "Frais et paiements", en: "Fees and payments" },
                description: {
                    fr: "Structures de frais, factures, paiements et reçus.",
                    en: "Fee structures, invoices, payments and receipts.",
                },
                type: "toggle",
            },
            {
                key: "module_reports",
                label: { fr: "Rapports", en: "Reports" },
                description: {
                    fr: "Rapports de frais, présences, notes et promotions.",
                    en: "Fee, attendance, grade and promotion reports.",
                },
                type: "toggle",
            },
            {
                key: "module_promotion",
                label: { fr: "Promotion", en: "Promotion" },
                description: {
                    fr: "Règles de passage et décisions de promotion.",
                    en: "Promotion rules and decisions.",
                },
                type: "toggle",
            },
            {
                key: "module_university",
                label: { fr: "Université", en: "University" },
                description: {
                    fr: "Inscriptions aux cours universitaires.",
                    en: "University course enrollments.",
                },
                type: "toggle",
            },
            {
                key: "module_notifications",
                label: { fr: "Notifications", en: "Notifications" },
                description: {
                    fr: "Modèles, envois et journaux de notifications.",
                    en: "Notification templates, delivery and logs.",
                },
                type: "toggle",
            },
            {
                key: "module_parent_portal",
                label: { fr: "Portail parents", en: "Parent portal" },
                description: {
                    fr: "Accès des parents aux informations de leurs enfants.",
                    en: "Parent access to their children's information.",
                },
                type: "toggle",
            },
        ],
    },
    {
        id: "access",
        label: { fr: "Contrôle d'accès", en: "Access control" },
        description: {
            fr: "Politiques de mot de passe, session et authentification.",
            en: "Password, session and authentication policy.",
        },
        icon: ShieldCheck,
        fields: [
            {
                key: "password_min_length",
                label: { fr: "Longueur minimale du mot de passe", en: "Minimum password length" },
                description: {
                    fr: "Nombre minimal de caractères pour les comptes de la plateforme et des écoles.",
                    en: "Minimum number of characters for platform and tenant accounts.",
                },
                type: "number",
                min: 6,
                max: 32,
                suffix: { fr: "caractères", en: "characters" },
            },
            {
                key: "session_timeout_minutes",
                label: { fr: "Durée de session", en: "Session lifetime" },
                description: {
                    fr: "Durée de validité du jeton d'accès.",
                    en: "Access token lifetime.",
                },
                type: "number",
                min: 15,
                max: 10080,
                suffix: { fr: "minutes", en: "minutes" },
            },
            {
                key: "max_login_attempts",
                label: { fr: "Tentatives de connexion", en: "Login attempts" },
                description: {
                    fr: "Nombre d'échecs autorisés avant verrouillage temporaire.",
                    en: "Failed attempts allowed before temporary lockout.",
                },
                type: "number",
                min: 3,
                max: 10,
            },
            {
                key: "lockout_minutes",
                label: { fr: "Durée du verrouillage", en: "Lockout duration" },
                description: {
                    fr: "Durée du verrouillage après trop de tentatives échouées.",
                    en: "Lockout duration after too many failed attempts.",
                },
                type: "number",
                min: 5,
                max: 120,
                suffix: { fr: "minutes", en: "minutes" },
            },
            {
                key: "mfa_required_platform",
                label: { fr: "MFA obligatoire pour la plateforme", en: "Require MFA for platform admins" },
                description: {
                    fr: "Exiger une authentification à deux facteurs pour les administrateurs plateforme.",
                    en: "Require multi-factor authentication for platform administrators.",
                },
                type: "toggle",
            },
        ],
    },
    {
        id: "academic",
        label: { fr: "Valeurs académiques", en: "Academic defaults" },
        description: {
            fr: "Barèmes, seuils et modèles appliqués aux nouvelles écoles.",
            en: "Scales, thresholds and templates applied to new schools.",
        },
        icon: GraduationCap,
        fields: [
            {
                key: "default_pass_mark",
                label: { fr: "Note de passage par défaut", en: "Default pass mark" },
                description: {
                    fr: "Seuil de réussite proposé aux nouveaux établissements.",
                    en: "Pass threshold proposed to new schools.",
                },
                type: "number",
                min: 0,
                max: 100,
                suffix: { fr: "%", en: "%" },
            },
            {
                key: "attendance_threshold",
                label: { fr: "Seuil de présence", en: "Attendance threshold" },
                description: {
                    fr: "Pourcentage minimal de présence pour la revue de promotion.",
                    en: "Minimum attendance percentage for promotion review.",
                },
                type: "number",
                min: 0,
                max: 100,
                suffix: { fr: "%", en: "%" },
            },
            {
                key: "academic_year_start_month",
                label: { fr: "Début de l'année académique", en: "Academic year start" },
                description: {
                    fr: "Mois de démarrage par défaut de l'année académique.",
                    en: "Default starting month of the academic year.",
                },
                type: "select",
                options: MONTHS,
                required: true,
            },
            {
                key: "grading_scale",
                label: { fr: "Barème de notation", en: "Grading scale" },
                description: {
                    fr: "Barème par défaut pour les nouvelles configurations.",
                    en: "Default scale for new grading configurations.",
                },
                type: "select",
                options: [
                    { value: "20_POINT", label: { fr: "Sur 20", en: "20-point" } },
                    { value: "100_POINT", label: { fr: "Sur 100", en: "100-point" } },
                    { value: "LETTER", label: { fr: "Lettres (A–F)", en: "Letter (A–F)" } },
                ],
                required: true,
            },
            {
                key: "report_card_template",
                label: { fr: "Modèle de bulletin", en: "Report card template" },
                description: {
                    fr: "Modèle utilisé par défaut pour les bulletins.",
                    en: "Template used by default for report cards.",
                },
                type: "select",
                options: [
                    { value: "STANDARD", label: { fr: "Standard", en: "Standard" } },
                    { value: "COMPETENCY", label: { fr: "Par compétences", en: "Competency-based" } },
                ],
                required: true,
            },
        ],
    },
    {
        id: "communication",
        label: { fr: "Communication", en: "Communication" },
        description: {
            fr: "Canaux, expéditeur et fenêtres de silence pour les notifications.",
            en: "Channels, sender identity and quiet hours for notifications.",
        },
        icon: MessageSquare,
        fields: [
            {
                key: "email_enabled",
                label: { fr: "Email", en: "Email" },
                description: {
                    fr: "Autoriser l'envoi de notifications par email.",
                    en: "Allow notification delivery by email.",
                },
                type: "toggle",
            },
            {
                key: "sms_enabled",
                label: { fr: "SMS", en: "SMS" },
                description: {
                    fr: "Autoriser l'envoi de notifications par SMS.",
                    en: "Allow notification delivery by SMS.",
                },
                type: "toggle",
            },
            {
                key: "whatsapp_enabled",
                label: { fr: "WhatsApp", en: "WhatsApp" },
                description: {
                    fr: "Autoriser l'envoi de notifications par WhatsApp.",
                    en: "Allow notification delivery by WhatsApp.",
                },
                type: "toggle",
            },
            {
                key: "notification_sender_name",
                label: { fr: "Nom de l'expéditeur", en: "Sender name" },
                description: {
                    fr: "Nom affiché sur les notifications sortantes.",
                    en: "Name displayed on outbound notifications.",
                },
                type: "text",
                required: true,
            },
            {
                key: "broadcast_notifications",
                label: { fr: "Mode diffusion", en: "Broadcast mode" },
                description: {
                    fr: "Envoyer via tous les canaux activés au lieu de l'ordre de repli.",
                    en: "Send through every enabled channel instead of fallback order.",
                },
                type: "toggle",
            },
            {
                key: "quiet_hours_start",
                label: { fr: "Début des heures calmes", en: "Quiet hours start" },
                description: {
                    fr: "Début de la période sans notifications non urgentes.",
                    en: "Start of the period without non-urgent notifications.",
                },
                type: "time",
            },
            {
                key: "quiet_hours_end",
                label: { fr: "Fin des heures calmes", en: "Quiet hours end" },
                description: {
                    fr: "Fin de la période sans notifications non urgentes.",
                    en: "End of the period without non-urgent notifications.",
                },
                type: "time",
            },
        ],
    },
    {
        id: "system",
        label: { fr: "Système", en: "System" },
        description: {
            fr: "Maintenance, sauvegardes et conservation des journaux d'audit.",
            en: "Maintenance, backups and audit log retention.",
        },
        icon: Wrench,
        fields: [
            {
                key: "maintenance_mode",
                label: { fr: "Mode maintenance", en: "Maintenance mode" },
                description: {
                    fr: "Seuls les administrateurs de la plateforme gardent l'accès. À l'activation, les administrateurs des établissements et les élèves sont prévenus par e-mail.",
                    en: "Only platform administrators keep access. Turning it on emails every institution administrator and student.",
                },
                type: "toggle",
            },
            {
                key: "maintenance_message",
                label: { fr: "Message de maintenance", en: "Maintenance message" },
                description: {
                    fr: "Message affiché aux utilisateurs pendant la maintenance.",
                    en: "Message displayed to users during maintenance.",
                },
                type: "textarea",
                span: true,
            },
            {
                key: "backup_retention_days",
                label: { fr: "Conservation des sauvegardes", en: "Backup retention" },
                description: {
                    fr: "Nombre de jours de conservation des sauvegardes.",
                    en: "Number of days backups are retained.",
                },
                type: "number",
                min: 7,
                max: 365,
                suffix: { fr: "jours", en: "days" },
            },
            {
                key: "audit_retention_days",
                label: { fr: "Conservation de l'audit", en: "Audit retention" },
                description: {
                    fr: "Nombre de jours de conservation des journaux d'audit.",
                    en: "Number of days audit records are retained.",
                },
                type: "number",
                min: 30,
                max: 3650,
                suffix: { fr: "jours", en: "days" },
            },
            {
                key: "health_contact",
                label: { fr: "Contact santé plateforme", en: "Platform health contact" },
                description: {
                    fr: "Adresse contactée pour les alertes de santé et incidents.",
                    en: "Contact address for health and incident alerts.",
                },
                type: "email",
            },
        ],
    },
    {
        id: "governance",
        label: { fr: "Gouvernance", en: "Governance" },
        description: {
            fr: "Traçabilité des modifications et portée des paramètres.",
            en: "Change traceability and configuration scope.",
        },
        icon: History,
        fields: [],
        readOnly: true,
    },
];
const ALL_FIELDS = SECTIONS.flatMap((section) => section.fields);
const FIELD_MAP = new Map(ALL_FIELDS.map((field) => [field.key, field]));
const MODULE_KEYS = SECTIONS.find((section) => section.id === "modules")?.fields.map((field) => field.key) ?? [];
function localized(value, isFrench) {
    return isFrench ? value.fr : value.en;
}
function formatDateTime(value, isFrench) {
    if (!value)
        return tx("common.never-saved");
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return value;
    return new Intl.DateTimeFormat(isFrench ? "fr-FR" : "en-GB", {
        dateStyle: "medium",
        timeStyle: "short",
    }).format(date);
}
function defaultValueFor(field) {
    if (field.defaultValue !== undefined)
        return field.defaultValue;
    return field.type === "toggle" ? "false" : "";
}
export default function PlatformConfigurationPage() {
    const { user } = useAuthStore();
    const isFrench = user?.language !== "EN";
    const [activeSectionId, setActiveSectionId] = useState(() => (typeof window !== "undefined" && window.location.hash === "#notification-emails" ? "communication" : SECTIONS[0].id));
    useEffect(() => {
        if (window.location.hash !== "#notification-emails")
            return undefined;
        const timer = setTimeout(() => document.getElementById("notification-emails")?.scrollIntoView({ behavior: "smooth", block: "start" }), 400);
        return () => clearTimeout(timer);
    }, []);
    const [items, setItems] = useState({});
    const [baseline, setBaseline] = useState({});
    const [meta, setMeta] = useState({});
    const [lastUpdatedAt, setLastUpdatedAt] = useState(null);
    const [subscriptionPolicy, setSubscriptionPolicy] = useState(null);
    const [policyLoading, setPolicyLoading] = useState(true);
    const [schools, setSchools] = useState([]);
    const [query, setQuery] = useState("");
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [resetting, setResetting] = useState(false);
    const [error, setError] = useState(null);
    const [notice, setNotice] = useState(null);
    const valueOf = (key) => {
        const field = FIELD_MAP.get(key);
        return items[key] ?? defaultValueFor(field ?? { key, type: "text", label: { fr: "", en: "" }, description: { fr: "", en: "" } });
    };
    const applyResponse = (response) => {
        const nextValues = {};
        const nextMeta = {};
        for (const item of response.items) {
            nextValues[item.key] = item.value ?? "";
            nextMeta[item.key] = item;
        }
        for (const field of ALL_FIELDS) {
            if (nextValues[field.key] === undefined) {
                nextValues[field.key] = defaultValueFor(field);
            }
        }
        setItems(nextValues);
        setBaseline(nextValues);
        setMeta(nextMeta);
        setLastUpdatedAt(response.last_updated_at);
    };
    const loadSettings = async () => {
        setLoading(true);
        setError(null);
        try {
            const [settingsResponse, schoolResponse] = await Promise.all([
                api.get("/platform-settings"),
                api.get("/schools").catch(() => []),
            ]);
            applyResponse(settingsResponse);
            setSchools(schoolResponse);
        }
        catch (e) {
            setError(e?.message || (tx("alerts.unable-to-load-configuration")));
        }
        finally {
            setLoading(false);
        }
    };
    useEffect(() => {
        void loadSettings();
    }, []);
    useEffect(() => {
        api
            .get("/platform/subscription-policy")
            .then(setSubscriptionPolicy)
            .catch(() => setSubscriptionPolicy(null))
            .finally(() => setPolicyLoading(false));
    }, []);
    const activeSection = SECTIONS.find((section) => section.id === activeSectionId) ?? SECTIONS[0];
    const dirtyKeys = useMemo(() => {
        if (loading)
            return [];
        return ALL_FIELDS.filter((field) => {
            const current = items[field.key] ?? defaultValueFor(field);
            const saved = baseline[field.key] ?? defaultValueFor(field);
            return current !== saved;
        }).map((field) => field.key);
    }, [baseline, items, loading]);
    const searchResults = useMemo(() => {
        const term = query.trim().toLowerCase();
        if (!term)
            return null;
        return SECTIONS.map((section) => {
            if (section.readOnly) {
                return {
                    ...section,
                    fields: localized(section.label, isFrench).toLowerCase().includes(term) ? [] : [],
                };
            }
            return {
                ...section,
                fields: section.fields.filter((field) => {
                    const haystack = [
                        field.key,
                        field.label.fr,
                        field.label.en,
                        field.description.fr,
                        field.description.en,
                    ]
                        .join(" ")
                        .toLowerCase();
                    return haystack.includes(term);
                }),
            };
        }).filter((section) => section.fields.length > 0);
    }, [isFrench, query]);
    const activeModules = MODULE_KEYS.filter((key) => valueOf(key) === "true").length;
    const totalModules = MODULE_KEYS.length;
    const activeSchools = schools.filter((school) => school.status === "ACTIVE").length;
    const maintenanceEnabled = valueOf("maintenance_mode") === "true";
    const hasChanges = dirtyKeys.length > 0;
    const setValue = (key, value) => {
        setItems((current) => ({ ...current, [key]: value }));
        setNotice(null);
    };
    const saveSettings = async () => {
        if (dirtyKeys.length === 0)
            return;
        setSaving(true);
        setError(null);
        setNotice(null);
        try {
            const values = Object.fromEntries(dirtyKeys.map((key) => [key, valueOf(key)]));
            const response = await api.put("/platform-settings", { values });
            applyResponse(response);
            setNotice(tx("platform.configuration-saved"));
        }
        catch (e) {
            setError(e?.message || (tx("alerts.save-failed")));
        }
        finally {
            setSaving(false);
        }
    };
    const discardChanges = () => {
        setItems(baseline);
        setNotice(null);
        setError(null);
    };
    const resetDefaults = async () => {
        const confirmed = await confirmDialog({
            title: "Reset platform settings?",
            message: tx("alerts.reset-all-platform-settings-to-their-defaults"),
            tone: "warning",
            confirmLabel: "Reset to defaults",
        });
        if (!confirmed)
            return;
        setResetting(true);
        setError(null);
        setNotice(null);
        try {
            const response = await api.post("/platform-settings/reset");
            applyResponse(response);
            setNotice(tx("platform.defaults-restored"));
        }
        catch (e) {
            setError(e?.message || (tx("alerts.reset-failed")));
        }
        finally {
            setResetting(false);
        }
    };
    const renderToggle = (field) => {
        const checked = valueOf(field.key) === "true";
        return (_jsx("button", { type: "button", role: "switch", "aria-checked": checked, "aria-label": localized(field.label, isFrench), onClick: () => setValue(field.key, checked ? "false" : "true"), className: `relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2 ${checked ? "bg-blue-600" : "bg-gray-300"}`, children: _jsx("span", { className: `inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform ${checked ? "translate-x-5" : "translate-x-0.5"}` }) }));
    };
    const renderControl = (field) => {
        if (field.type === "toggle")
            return renderToggle(field);
        if (field.type === "select") {
            return (_jsx("select", { value: valueOf(field.key), onChange: (event) => setValue(field.key, event.target.value), className: "h-10 w-full rounded-md border border-input bg-background px-3 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2", children: field.options?.map((option) => (_jsx("option", { value: option.value, children: localized(option.label, isFrench) }, option.value))) }));
        }
        if (field.type === "textarea") {
            return (_jsx("textarea", { value: valueOf(field.key), onChange: (event) => setValue(field.key, event.target.value), rows: 3, className: "w-full rounded-md border border-input bg-background px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2" }));
        }
        if (field.type === "number") {
            return (_jsxs("div", { className: "relative", children: [_jsx(Input, { type: "number", min: field.min, max: field.max, value: valueOf(field.key), onChange: (event) => setValue(field.key, event.target.value), className: field.suffix ? "pr-24" : undefined }), field.suffix && (_jsx("span", { className: "pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs text-gray-500", children: localized(field.suffix, isFrench) }))] }));
        }
        return (_jsx(Input, { type: field.type, value: valueOf(field.key), onChange: (event) => setValue(field.key, event.target.value) }));
    };
    const renderFieldRow = (field) => {
        const isDirty = dirtyKeys.includes(field.key);
        return (_jsxs("div", { className: `grid gap-3 border-b border-gray-100 py-4 last:border-0 sm:grid-cols-[minmax(0,1fr)_280px] sm:items-center ${field.span ? "sm:grid-cols-1" : ""}`, children: [_jsxs("div", { className: "min-w-0", children: [_jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsx("p", { className: "text-sm font-medium text-gray-900", children: localized(field.label, isFrench) }), field.required && (_jsx("span", { className: "rounded-full bg-gray-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-gray-500", children: tx("common.required") })), isDirty && (_jsx("span", { className: "rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-amber-700", children: tx("common.changed-2") }))] }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: localized(field.description, isFrench) })] }), _jsx("div", { className: field.span ? "sm:pt-1" : "sm:justify-self-end sm:w-[280px]", children: renderControl(field) })] }, field.key));
    };
    const renderSectionContent = (section, showHeader = true) => {
        if (section.readOnly) {
            const updatedValues = Object.values(meta).filter((item) => item.updated_at);
            return (_jsxs("div", { className: "space-y-4", children: [showHeader && (_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold text-gray-900", children: localized(section.label, isFrench) }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: localized(section.description, isFrench) })] })), _jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("common.scope-and-traceability") }) }), _jsxs(CardContent, { className: "space-y-4 pb-6 text-sm text-gray-600", children: [_jsxs("div", { className: "rounded-lg border border-blue-100 bg-blue-50 p-4 text-blue-900", children: [_jsx("p", { className: "font-medium", children: tx("common.global-platform-configuration") }), _jsx("p", { className: "mt-1 text-blue-800", children: tx("common.these-values-establish-the-boundaries-allowed-for-schools-a-tenant") })] }), _jsxs("dl", { className: "grid gap-4 sm:grid-cols-2", children: [_jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.last-saved") }), _jsx("dd", { className: "mt-1 text-gray-900", children: formatDateTime(lastUpdatedAt, isFrench) })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.tracked-settings") }), _jsx("dd", { className: "mt-1 text-gray-900", children: updatedValues.length })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.last-administrator") }), _jsx("dd", { className: "mt-1 text-gray-900", children: updatedValues[0]?.updated_by ? `#${updatedValues[0].updated_by}` : "—" })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.environment") }), _jsx("dd", { className: "mt-1 text-gray-900", children: tx("common.production") })] })] }), _jsxs("div", { className: "rounded-lg border border-dashed border-gray-300 p-4", children: [_jsx("p", { className: "font-medium text-gray-800", children: tx("common.version-history") }), _jsx("p", { className: "mt-1 text-gray-500", children: tx("common.detailed-version-history-will-appear-once-configuration-versioning-is-enabled") })] })] })] })] }));
        }
        const moduleSection = section.id === "modules";
        return (_jsxs("div", { className: "space-y-4", children: [showHeader && (_jsxs("div", { children: [_jsx("h2", { className: "text-lg font-semibold text-gray-900", children: localized(section.label, isFrench) }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: localized(section.description, isFrench) })] })), moduleSection ? (_jsx("div", { className: "grid gap-3 sm:grid-cols-2", children: section.fields.map((field) => {
                        const isDirty = dirtyKeys.includes(field.key);
                        return (_jsxs("div", { className: `flex items-start justify-between gap-4 rounded-xl border bg-white p-4 shadow-sm ${isDirty ? "border-amber-300" : "border-gray-200"}`, children: [_jsxs("div", { className: "min-w-0", children: [_jsxs("div", { className: "flex items-center gap-2", children: [_jsx("p", { className: "text-sm font-medium text-gray-900", children: localized(field.label, isFrench) }), isDirty && _jsx("span", { className: "h-1.5 w-1.5 rounded-full bg-amber-500" })] }), _jsx("p", { className: "mt-1 text-sm text-gray-500", children: localized(field.description, isFrench) })] }), renderToggle(field)] }, field.key));
                    }) })) : (_jsx(Card, { children: _jsx(CardContent, { className: "px-6 py-2", children: section.fields.map(renderFieldRow) }) })), section.id === "general" && _jsx(PlatformLogoCard, {}), section.id === "general" && _jsx(PlatformNumberingCard, {}), section.id === "communication" && _jsx(NotificationRecipientsCard, {})] }));
    };
    if (loading) {
        return (_jsx("div", { className: "flex min-h-[60vh] items-center justify-center", children: _jsxs("div", { className: "flex items-center gap-3 text-sm text-gray-500", children: [_jsx(Loader2, { className: "h-5 w-5 animate-spin" }), tx("common.loading-configuration")] }) }));
    }
    return (_jsxs("div", { className: "space-y-6 pb-24", children: [_jsxs("div", { className: "flex flex-col gap-4 xl:flex-row xl:items-start xl:justify-between", children: [_jsxs("div", { children: [_jsxs("div", { className: "flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.18em] text-blue-600", children: [_jsx(SlidersHorizontal, { className: "h-4 w-4" }), tx("common.platform-administration")] }), _jsx("h1", { className: "mt-2 text-2xl font-bold text-gray-900", children: tx("common.configuration-center") }), _jsx("p", { className: "mt-1 max-w-2xl text-gray-600", children: tx("common.define-global-defaults-available-modules-security-policy-and-communication-rules") })] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsxs(Badge, { variant: "outline", className: "border-blue-200 bg-blue-50 text-blue-700", children: [_jsx(Globe, { className: "mr-1 h-3.5 w-3.5" }), tx("common.global-scope")] }), hasChanges ? (_jsxs(Badge, { variant: "outline", className: "border-amber-200 bg-amber-50 text-amber-700", children: [_jsx(AlertTriangle, { className: "mr-1 h-3.5 w-3.5" }), dirtyKeys.length, " ", tx("common.change-s")] })) : (_jsxs(Badge, { variant: "outline", className: "border-green-200 bg-green-50 text-green-700", children: [_jsx(CheckCircle2, { className: "mr-1 h-3.5 w-3.5" }), tx("common.up-to-date")] })), _jsxs(Link, { href: "/platform/schools", className: "inline-flex h-9 items-center rounded-md border border-gray-200 bg-white px-3 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-50", children: [_jsx(Building2, { className: "mr-2 h-4 w-4" }), tx("common.schools")] })] })] }), error && (_jsxs("div", { className: "flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800", children: [_jsx(AlertTriangle, { className: "mt-0.5 h-4 w-4 shrink-0" }), _jsx("div", { className: "flex-1", children: error }), _jsxs(Button, { type: "button", variant: "outline", size: "sm", onClick: () => void loadSettings(), children: [_jsx(RefreshCw, { className: "mr-2 h-3.5 w-3.5" }), tx("common.retry")] })] })), notice && (_jsxs("div", { className: "flex items-center gap-3 rounded-xl border border-green-200 bg-green-50 p-4 text-sm text-green-800", children: [_jsx(CheckCircle2, { className: "h-4 w-4 shrink-0" }), notice] })), _jsxs(Card, { className: "border-blue-200 bg-blue-50/40", children: [_jsxs(CardHeader, { className: "pb-2", children: [_jsxs("div", { className: "flex flex-wrap items-center justify-between gap-2", children: [_jsx(CardTitle, { className: "text-base", children: tx("common.subscription-policy-environment") }), _jsx(Badge, { variant: "outline", className: "border-blue-200 bg-white text-blue-700", children: tx("common.environment-managed-read-only") })] }), _jsx("p", { className: "text-sm text-gray-600", children: tx("common.these-values-come-from-the-platform-environment-configuration-they-cannot") })] }), _jsx(CardContent, { children: policyLoading ? (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.loading-subscription-policy") })) : subscriptionPolicy ? (_jsxs("dl", { className: "grid gap-4 sm:grid-cols-2 xl:grid-cols-4", children: [_jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.grace-days") }), _jsxs("dd", { className: "mt-1 text-lg font-semibold text-gray-900", children: [subscriptionPolicy.grace_days, " ", _jsx("span", { className: "text-xs font-normal text-gray-500", children: tx("subscription.days") })] })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.reminder-lead-days") }), _jsxs("dd", { className: "mt-1 text-lg font-semibold text-gray-900", children: [subscriptionPolicy.reminder_lead_days?.length
                                                    ? subscriptionPolicy.reminder_lead_days.join(", ")
                                                    : "—", " ", _jsx("span", { className: "text-xs font-normal text-gray-500", children: tx("subscription.days") })] })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.reminders") }), _jsx("dd", { className: "mt-1 text-lg font-semibold text-gray-900", children: subscriptionPolicy.reminders_enabled
                                                ? tx("common.enabled-2")
                                                : tx("common.disabled-3") })] }), _jsxs("div", { children: [_jsx("dt", { className: "text-xs font-semibold uppercase tracking-wide text-gray-500", children: tx("common.check-hours") }), _jsx("dd", { className: "mt-1 text-lg font-semibold text-gray-900", children: subscriptionPolicy.reminder_check_hours ?? "—" })] })] })) : (_jsx("p", { className: "text-sm text-gray-500", children: tx("common.subscription-policy-unavailable") })) })] }), _jsxs("div", { className: "grid gap-4 sm:grid-cols-2 xl:grid-cols-4", children: [_jsx(Card, { className: "border-gray-200", children: _jsxs(CardContent, { className: "flex items-center gap-4 p-5", children: [_jsx("div", { className: "rounded-lg bg-blue-50 p-2.5 text-blue-600", children: _jsx(Building2, { className: "h-5 w-5" }) }), _jsxs("div", { children: [_jsx("p", { className: "text-xs font-medium uppercase tracking-wide text-gray-500", children: tx("common.institutions") }), _jsx("p", { className: "text-xl font-bold text-gray-900", children: schools.length }), _jsxs("p", { className: "text-xs text-gray-500", children: [activeSchools, " ", tx("common.active-5")] })] })] }) }), _jsx(Card, { className: "border-gray-200", children: _jsxs(CardContent, { className: "flex items-center gap-4 p-5", children: [_jsx("div", { className: "rounded-lg bg-violet-50 p-2.5 text-violet-600", children: _jsx(Layers, { className: "h-5 w-5" }) }), _jsxs("div", { children: [_jsx("p", { className: "text-xs font-medium uppercase tracking-wide text-gray-500", children: tx("common.active-modules") }), _jsxs("p", { className: "text-xl font-bold text-gray-900", children: [activeModules, "/", totalModules] }), _jsx("p", { className: "text-xs text-gray-500", children: tx("common.globally-available") })] })] }) }), _jsx(Card, { className: "border-gray-200", children: _jsxs(CardContent, { className: "flex items-center gap-4 p-5", children: [_jsx("div", { className: `rounded-lg p-2.5 ${maintenanceEnabled ? "bg-amber-50 text-amber-600" : "bg-green-50 text-green-600"}`, children: _jsx(Wrench, { className: "h-5 w-5" }) }), _jsxs("div", { children: [_jsx("p", { className: "text-xs font-medium uppercase tracking-wide text-gray-500", children: tx("common.maintenance") }), _jsx("p", { className: "text-xl font-bold text-gray-900", children: maintenanceEnabled
                                                ? tx("common.active")
                                                : tx("common.normal") }), _jsx("p", { className: "text-xs text-gray-500", children: tx("common.platform-state") })] })] }) }), _jsx(Card, { className: "border-gray-200", children: _jsxs(CardContent, { className: "flex items-center gap-4 p-5", children: [_jsx("div", { className: "rounded-lg bg-gray-100 p-2.5 text-gray-600", children: _jsx(History, { className: "h-5 w-5" }) }), _jsxs("div", { children: [_jsx("p", { className: "text-xs font-medium uppercase tracking-wide text-gray-500", children: tx("common.last-saved") }), _jsx("p", { className: "text-sm font-semibold text-gray-900", children: formatDateTime(lastUpdatedAt, isFrench) }), _jsx("p", { className: "text-xs text-gray-500", children: tx("common.tracked-by-administrator") })] })] }) })] }), _jsxs("div", { className: "grid gap-6 xl:grid-cols-[220px_minmax(0,1fr)_270px]", children: [_jsx("aside", { className: "xl:sticky xl:top-6 xl:self-start", children: _jsxs("div", { className: "rounded-xl border border-gray-200 bg-white p-2 shadow-sm", children: [_jsx("p", { className: "px-3 pb-2 pt-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-gray-400", children: tx("common.sections") }), _jsx("nav", { className: "space-y-1", "aria-label": tx("common.configuration-sections"), children: SECTIONS.map((section) => {
                                        const Icon = section.icon;
                                        const sectionDirty = section.fields.filter((field) => dirtyKeys.includes(field.key)).length;
                                        const isActive = section.id === activeSectionId && !query;
                                        return (_jsxs("button", { type: "button", onClick: () => {
                                                setActiveSectionId(section.id);
                                                setQuery("");
                                            }, className: `flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors ${isActive
                                                ? "bg-blue-50 font-medium text-blue-700"
                                                : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"}`, children: [_jsx(Icon, { className: "h-4 w-4 shrink-0" }), _jsx("span", { className: "flex-1 truncate", children: localized(section.label, isFrench) }), sectionDirty > 0 && (_jsx("span", { className: "rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700", children: sectionDirty })), isActive && _jsx(ChevronRight, { className: "h-3.5 w-3.5" })] }, section.id));
                                    }) })] }) }), _jsxs("section", { className: "min-w-0 space-y-4", children: [_jsxs("div", { className: "relative", children: [_jsx(Search, { className: "pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-gray-400" }), _jsx(Input, { value: query, onChange: (event) => setQuery(event.target.value), placeholder: tx("common.search-a-setting-modules-security-email"), className: "pl-9" })] }), query ? (_jsxs("div", { className: "space-y-6", children: [_jsxs("div", { className: "flex items-center justify-between", children: [_jsxs("p", { className: "text-sm font-medium text-gray-700", children: [tx("common.results-for"), " ", _jsxs("span", { className: "text-gray-900", children: ["\u201C", query, "\u201D"] })] }), _jsx("button", { type: "button", onClick: () => setQuery(""), className: "text-sm font-medium text-blue-600 hover:text-blue-700", children: tx("common.clear") })] }), searchResults && searchResults.length > 0 ? (searchResults.map((section) => (_jsx("div", { children: renderSectionContent(section) }, section.id)))) : (_jsx(Card, { children: _jsx(CardContent, { className: "px-6 py-10 text-center text-sm text-gray-500", children: tx("common.no-setting-matches-this-search") }) }))] })) : (renderSectionContent(activeSection))] }), _jsxs("aside", { className: "space-y-4 xl:sticky xl:top-6 xl:self-start", children: [_jsxs(Card, { className: "border-gray-200", children: [_jsx(CardHeader, { className: "pb-3", children: _jsx(CardTitle, { className: "text-base", children: tx("common.scope-and-inheritance") }) }), _jsxs(CardContent, { className: "space-y-3 pb-6 text-sm text-gray-600", children: [_jsxs("div", { className: "flex gap-2", children: [_jsx(Globe, { className: "mt-0.5 h-4 w-4 shrink-0 text-blue-600" }), _jsx("p", { children: tx("common.global-values-defined-by-the-platform-and-applied-to-all") })] }), _jsxs("div", { className: "flex gap-2", children: [_jsx(ShieldCheck, { className: "mt-0.5 h-4 w-4 shrink-0 text-green-600" }), _jsx("p", { children: tx("common.restrictions-enforced-here-cannot-be-overridden-by-a-school-administrator") })] }), _jsxs("div", { className: "flex gap-2", children: [_jsx(Layers, { className: "mt-0.5 h-4 w-4 shrink-0 text-violet-600" }), _jsx("p", { children: tx("common.disabled-modules-are-removed-from-tenant-configuration") })] })] })] }), _jsxs(Card, { className: "border-gray-200", children: [_jsx(CardHeader, { className: "pb-3", children: _jsx(CardTitle, { className: "text-base", children: localized(activeSection.label, isFrench) }) }), _jsxs(CardContent, { className: "space-y-3 pb-6 text-sm text-gray-600", children: [_jsx("p", { children: localized(activeSection.description, isFrench) }), _jsxs("div", { className: "flex items-center justify-between rounded-lg bg-gray-50 px-3 py-2", children: [_jsx("span", { children: tx("common.fields") }), _jsx("span", { className: "font-semibold text-gray-900", children: activeSection.readOnly ? "—" : activeSection.fields.length })] }), _jsxs("div", { className: "flex items-center justify-between rounded-lg bg-gray-50 px-3 py-2", children: [_jsx("span", { children: tx("common.changed-2") }), _jsx("span", { className: dirtyKeys.length ? "font-semibold text-amber-700" : "font-semibold text-gray-900", children: dirtyKeys.length })] })] })] }), hasChanges && (_jsxs("div", { className: "rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900", children: [_jsxs("div", { className: "flex items-center gap-2 font-medium", children: [_jsx(AlertTriangle, { className: "h-4 w-4" }), tx("common.unsaved-changes")] }), _jsx("p", { className: "mt-1 text-amber-800", children: tx("common.save-or-discard-your-changes-before-leaving-this-page") })] }))] })] }), _jsx("div", { className: "fixed bottom-0 left-0 right-0 z-30 border-t border-gray-200 bg-white/95 px-4 py-3 shadow-[0_-8px_24px_rgba(15,23,42,0.06)] backdrop-blur sm:px-6 md:left-64", children: _jsxs("div", { className: "mx-auto flex max-w-[1400px] flex-col gap-3 sm:flex-row sm:items-center sm:justify-between", children: [_jsxs("div", { className: "text-sm text-gray-600", children: [hasChanges ? (_jsxs("span", { className: "font-medium text-amber-700", children: [dirtyKeys.length, " ", tx("common.setting-s-changed")] })) : (_jsxs("span", { className: "inline-flex items-center gap-2 text-green-700", children: [_jsx(CheckCircle2, { className: "h-4 w-4" }), tx("common.all-settings-are-saved")] })), lastUpdatedAt && (_jsxs("span", { className: "ml-2 hidden text-gray-400 sm:inline", children: ["\u00B7 ", formatDateTime(lastUpdatedAt, isFrench)] }))] }), _jsxs("div", { className: "flex flex-wrap items-center gap-2", children: [_jsxs(Button, { type: "button", variant: "outline", onClick: resetDefaults, disabled: saving || resetting, children: [resetting ? _jsx(Loader2, { className: "mr-2 h-4 w-4 animate-spin" }) : _jsx(RotateCcw, { className: "mr-2 h-4 w-4" }), tx("common.reset-defaults")] }), _jsx(Button, { type: "button", variant: "ghost", onClick: discardChanges, disabled: !hasChanges || saving || resetting, children: tx("common.discard") }), _jsxs(Button, { type: "button", onClick: saveSettings, disabled: !hasChanges || saving || resetting, children: [saving ? _jsx(Loader2, { className: "mr-2 h-4 w-4 animate-spin" }) : _jsx(Save, { className: "mr-2 h-4 w-4" }), tx("common.save-changes")] })] })] }) })] }));
}

/** Platform logo: every institution without its own logo shows this one. */
function PlatformLogoCard() {
    const branding = useBranding();
    return (_jsxs(Card, { children: [_jsx(CardHeader, { children: _jsx(CardTitle, { className: "text-base", children: tx("common.platform-logo") }) }), _jsxs(CardContent, { className: "space-y-3 pb-6", children: [_jsx("p", { className: "text-sm text-gray-500", children: tx("common.shown-everywhere-for-institutions-that-have-not-uploaded-their-own-logo") }), _jsx(LogoUploader, { uploadPath: "/platform/branding/logo", removePath: "/platform/branding/logo", currentUrl: branding.logoUrl, hasOwnLogo: branding.hasLogo })] })] }));
}
