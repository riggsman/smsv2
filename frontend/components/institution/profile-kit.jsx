/**
 * Building blocks for the institution profile page, shared by the tenant view
 * (/institution/profile) and the platform view (/platform/schools/:id) so both
 * look the same.
 */
import { Building2, CalendarDays, Globe2, MapPin, Users } from "lucide-react";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";

const SECTION_LABELS = { FR: "Francophone", EN: "Anglophone", BILINGUAL: "Bilingual" };
const LANGUAGE_LABELS = { FR: "Français", EN: "English" };

export const inputClass =
    "flex h-10 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-sm " +
    "placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 " +
    "disabled:cursor-not-allowed disabled:bg-slate-50 disabled:text-slate-500";

export function sectionLabel(value) {
    return SECTION_LABELS[value] || value || "";
}

export function languageLabel(value) {
    return LANGUAGE_LABELS[value] || value || "";
}

function statusTone(status) {
    if (status === "ACTIVE")
        return "bg-emerald-50 text-emerald-700 ring-emerald-600/20";
    if (status === "SUSPENDED" || status === "CLOSED")
        return "bg-red-50 text-red-700 ring-red-600/20";
    return "bg-slate-100 text-slate-600 ring-slate-500/20";
}

export function StatusPill({ status }) {
    const { tr } = useI18n();
    if (!status)
        return null;
    return (
        <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${statusTone(status)}`}>
            <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
            {tr(status.charAt(0) + status.slice(1).toLowerCase())}
        </span>
    );
}

function Chip({ children }) {
    return (
        <span className="inline-flex items-center rounded-full bg-white/10 px-2.5 py-0.5 text-xs font-medium text-white ring-1 ring-inset ring-white/20">
            {children}
        </span>
    );
}

function Fact({ icon: Icon, label, value }) {
    return (
        <div className="flex items-center gap-3 px-5 py-4">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                <Icon className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
                <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
                <div className="truncate text-sm font-semibold text-slate-900">{value || "—"}</div>
            </div>
        </div>
    );
}

/**
 * Banner with the logo, name, motto and key facts.
 * `back` and `actions` are optional nodes (a link above the banner, buttons on the right).
 */
export function ProfileHeader({ institution, logoUrl, back, actions, eyebrow }) {
    const { tr, language } = useI18n();
    if (!institution)
        return null;
    const created = institution.created_at
        ? new Date(institution.created_at).toLocaleDateString(language === "FR" ? "fr-FR" : "en-GB", { dateStyle: "medium" })
        : null;
    return (
        <div className="space-y-3">
            {back}
            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
                <div className="relative bg-gradient-to-r from-slate-900 via-indigo-900 to-indigo-700 px-6 pb-6 pt-6 sm:px-8">
                    <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
                        <div className="flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-white p-2 shadow-lg ring-4 ring-white/20">
                            {logoUrl
                                ? <img src={logoUrl} alt={tr("Logo")} className="max-h-full max-w-full object-contain" />
                                : <Building2 className="h-10 w-10 text-slate-300" aria-hidden="true" />}
                        </div>
                        <div className="min-w-0 flex-1 text-white">
                            {eyebrow ? <div className="mb-1 text-xs font-semibold uppercase tracking-widest text-indigo-200">{eyebrow}</div> : null}
                            <h1 className="truncate text-2xl font-bold tracking-tight sm:text-3xl">{institution.name}</h1>
                            {institution.motto
                                ? <p className="mt-1 truncate text-sm italic text-indigo-100">“{institution.motto}”</p>
                                : null}
                            <div className="mt-3 flex flex-wrap items-center gap-2">
                                <StatusPill status={institution.status} />
                                {institution.code ? <Chip>{institution.code}</Chip> : null}
                                {institution.institution_type_name || institution.institution_type_code
                                    ? <Chip>{institution.institution_type_name || institution.institution_type_code}</Chip>
                                    : null}
                                {institution.section ? <Chip>{tr(sectionLabel(institution.section))}</Chip> : null}
                            </div>
                        </div>
                        {actions ? <div className="flex shrink-0 flex-wrap gap-2">{actions}</div> : null}
                    </div>
                </div>
                <div className="grid grid-cols-2 divide-x divide-y divide-slate-100 sm:grid-cols-4 sm:divide-y-0">
                    <Fact icon={MapPin} label={tr("City")} value={institution.city} />
                    <Fact icon={Users} label={tr("Members")} value={String(institution.membership_count ?? 0)} />
                    <Fact icon={Globe2} label={tr("Language")} value={languageLabel(institution.language)} />
                    <Fact icon={CalendarDays} label={tr("Created")} value={created} />
                </div>
            </section>
        </div>
    );
}

/** A titled group of fields: heading on the left, fields on the right (stacked on small screens). */
export function ProfileSection({ title, description, children, footer }) {
    return (
        <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="grid gap-6 p-6 md:grid-cols-3">
                <div>
                    <h2 className="text-base font-semibold text-slate-900">{title}</h2>
                    {description ? <p className="mt-1 text-sm leading-6 text-slate-500">{description}</p> : null}
                </div>
                <div className="grid gap-4 sm:grid-cols-2 md:col-span-2">{children}</div>
            </div>
            {footer ? <div className="border-t border-slate-100 bg-slate-50/60 px-6 py-3">{footer}</div> : null}
        </section>
    );
}

export function Field({ label, htmlFor, hint, wide, children }) {
    return (
        <div className={`space-y-1.5 ${wide ? "sm:col-span-2" : ""}`}>
            <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-700">{label}</label>
            {children}
            {hint ? <p className="text-xs text-slate-500">{hint}</p> : null}
        </div>
    );
}

/** A card for the side column. */
export function SideCard({ title, description, children }) {
    return (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
            {description ? <p className="mt-1 text-xs leading-5 text-slate-500">{description}</p> : null}
            <div className="mt-4">{children}</div>
        </section>
    );
}

/** On/off switch. */
export function Toggle({ checked, disabled, onChange, label }) {
    return (
        <button
            type="button"
            role="switch"
            aria-checked={Boolean(checked)}
            aria-label={label}
            disabled={disabled}
            onClick={() => onChange(!checked)}
            className={`relative inline-flex h-6 w-11 shrink-0 items-center rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-indigo-500/40 disabled:cursor-not-allowed disabled:opacity-50 ${checked ? "bg-indigo-600" : "bg-slate-300"}`}
        >
            <span className={`inline-block h-5 w-5 transform rounded-full bg-white shadow transition-transform ${checked ? "translate-x-5" : "translate-x-0.5"}`} />
        </button>
    );
}

export function Notice({ tone = "error", children }) {
    if (!children)
        return null;
    const tones = {
        error: "border-red-200 bg-red-50 text-red-700",
        success: "border-emerald-200 bg-emerald-50 text-emerald-700",
        info: "border-slate-200 bg-slate-50 text-slate-700",
    };
    return <div className={`rounded-lg border px-4 py-3 text-sm ${tones[tone]}`} role={tone === "error" ? "alert" : "status"}>{children}</div>;
}

/** Sticky bar shown while the form has unsaved changes. */
export function SaveBar({ dirty, saving, onDiscard, formId }) {
    const { tr } = useI18n();
    if (!dirty)
        return null;
    return (
        <div className="sticky bottom-4 z-20 mx-auto flex max-w-3xl items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white/95 px-5 py-3 shadow-lg backdrop-blur">
            <span className="text-sm font-medium text-slate-700">{tr("You have unsaved changes")}</span>
            <div className="flex gap-2">
                <Button type="button" variant="outline" size="sm" disabled={saving} onClick={onDiscard}>{tr("Discard")}</Button>
                <Button type="submit" form={formId} size="sm" disabled={saving}>{saving ? tr("Saving...") : tr("Save changes")}</Button>
            </div>
        </div>
    );
}

export const TIMEZONES = [
    "Africa/Douala",
    "Africa/Lagos",
    "Africa/Kinshasa",
    "Africa/Libreville",
    "Africa/Ndjamena",
    "Africa/Bangui",
    "Africa/Malabo",
    "Africa/Brazzaville",
    "Africa/Abidjan",
    "Africa/Dakar",
    "Africa/Nairobi",
    "Europe/Paris",
    "Europe/London",
    "UTC",
];

/** Profile fields shared by both views, given the form state and an update(field, value). */
export function ProfileFields({ form, update, disabled }) {
    const { tr } = useI18n();
    return (
        <>
            <ProfileSection
                title={tr("Identity")}
                description={tr("How the institution is named and presented on documents and in the app.")}
            >
                <Field label={tr("Name")} htmlFor="profile-name" wide>
                    <input id="profile-name" className={inputClass} value={form.name} onChange={(e) => update("name", e.target.value)} disabled={disabled} required />
                </Field>
                <Field label={tr("Code")} htmlFor="profile-code" hint={tr("Internal reference, unique across the platform.")}>
                    <input id="profile-code" className={inputClass} value={form.code} onChange={(e) => update("code", e.target.value)} disabled={disabled} placeholder="INST-001" />
                </Field>
                <Field label={tr("Section")} htmlFor="profile-section">
                    <select id="profile-section" className={inputClass} value={form.section} onChange={(e) => update("section", e.target.value)} disabled={disabled}>
                        <option value="FR">{tr("Francophone")}</option>
                        <option value="EN">{tr("Anglophone")}</option>
                        <option value="BILINGUAL">{tr("Bilingual")}</option>
                    </select>
                </Field>
                <Field label={tr("Motto")} htmlFor="profile-motto" wide hint={tr("Printed under the name on report cards and letters.")}>
                    <input id="profile-motto" className={inputClass} value={form.motto} onChange={(e) => update("motto", e.target.value)} disabled={disabled} />
                </Field>
            </ProfileSection>
            <ProfileSection
                title={tr("Contact")}
                description={tr("Where parents, students and partners can reach the institution.")}
            >
                <Field label={tr("Email")} htmlFor="profile-email">
                    <input id="profile-email" type="email" className={inputClass} value={form.email} onChange={(e) => update("email", e.target.value)} disabled={disabled} placeholder="contact@school.cm" />
                </Field>
                <Field label={tr("Phone")} htmlFor="profile-phone">
                    <input id="profile-phone" type="tel" className={inputClass} value={form.phone} onChange={(e) => update("phone", e.target.value)} disabled={disabled} placeholder="+237 6XX XXX XXX" />
                </Field>
                <Field label={tr("City")} htmlFor="profile-city">
                    <input id="profile-city" className={inputClass} value={form.city} onChange={(e) => update("city", e.target.value)} disabled={disabled} />
                </Field>
                <Field label={tr("Address")} htmlFor="profile-address">
                    <input id="profile-address" className={inputClass} value={form.address} onChange={(e) => update("address", e.target.value)} disabled={disabled} />
                </Field>
            </ProfileSection>
            <ProfileSection
                title={tr("Regional settings")}
                description={tr("Language and time zone used for documents, emails and dates.")}
            >
                <Field label={tr("Language")} htmlFor="profile-language">
                    <select id="profile-language" className={inputClass} value={form.language} onChange={(e) => update("language", e.target.value)} disabled={disabled}>
                        <option value="FR">Français</option>
                        <option value="EN">English</option>
                    </select>
                </Field>
                <Field label={tr("Time zone")} htmlFor="profile-timezone">
                    <select id="profile-timezone" className={inputClass} value={form.timezone} onChange={(e) => update("timezone", e.target.value)} disabled={disabled}>
                        {(TIMEZONES.includes(form.timezone) ? TIMEZONES : [form.timezone, ...TIMEZONES]).filter(Boolean).map((zone) => (
                            <option key={zone} value={zone}>{zone}</option>
                        ))}
                    </select>
                </Field>
            </ProfileSection>
        </>
    );
}

export const EMPTY_PROFILE = {
    name: "",
    section: "FR",
    city: "",
    phone: "",
    code: "",
    email: "",
    address: "",
    motto: "",
    language: "FR",
    timezone: "Africa/Douala",
};

export function profileForm(data) {
    return {
        name: data.name || "",
        section: data.section || "FR",
        city: data.city || "",
        phone: data.phone || "",
        code: data.code || "",
        email: data.email || "",
        address: data.address || "",
        motto: data.motto || "",
        language: data.language || "FR",
        timezone: data.timezone || "Africa/Douala",
    };
}

export function profilePayload(form) {
    return {
        name: form.name.trim(),
        section: form.section,
        city: form.city.trim() || null,
        phone: form.phone.trim() || null,
        code: form.code.trim() || null,
        email: form.email.trim() || null,
        address: form.address.trim() || null,
        motto: form.motto.trim() || null,
        language: form.language,
        timezone: form.timezone,
    };
}

export function sameForm(a, b) {
    return Object.keys({ ...a, ...b }).every((key) => (a?.[key] ?? "") === (b?.[key] ?? ""));
}

export function ProfileSkeleton() {
    return (
        <div className="space-y-6" aria-busy="true">
            <div className="h-48 animate-pulse rounded-2xl bg-slate-200" />
            <div className="grid gap-6 lg:grid-cols-3">
                <div className="space-y-6 lg:col-span-2">
                    <div className="h-56 animate-pulse rounded-xl bg-slate-100" />
                    <div className="h-48 animate-pulse rounded-xl bg-slate-100" />
                </div>
                <div className="h-64 animate-pulse rounded-xl bg-slate-100" />
            </div>
        </div>
    );
}

const SUBSCRIPTION_STATES = {
    ACTIVE: { label: "Active", tone: "bg-emerald-50 text-emerald-700 ring-emerald-600/20", bar: "bg-emerald-500" },
    EXPIRING_SOON: { label: "Expiring soon", tone: "bg-amber-50 text-amber-700 ring-amber-600/20", bar: "bg-amber-500" },
    EXPIRED_SOFT: { label: "Expired (grace period)", tone: "bg-orange-50 text-orange-700 ring-orange-600/20", bar: "bg-orange-500" },
    EXPIRED_HARD: { label: "Expired", tone: "bg-red-50 text-red-700 ring-red-600/20", bar: "bg-red-500" },
    CANCELLED: { label: "Cancelled", tone: "bg-slate-100 text-slate-600 ring-slate-500/20", bar: "bg-slate-400" },
};

const BILLING_LABELS = { MONTHLY: "Monthly", QUARTERLY: "Quarterly", YEARLY: "Yearly", ANNUAL: "Yearly", TERM: "Per term" };

function SubscriptionFact({ label, value }) {
    return (
        <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
            <dd className="mt-1 text-sm font-semibold text-slate-900">{value || "—"}</dd>
        </div>
    );
}

/**
 * The institution's subscription: plan, state, period and what it allows.
 * `data` is the /subscriptions/current shape ({access, starts_at, expires_at}).
 * `action` is an optional link or button (manage / renew).
 */
export function SubscriptionSection({ data, loading, action }) {
    const { tr, language } = useI18n();
    const locale = language === "FR" ? "fr-FR" : "en-GB";
    const date = (value) => (value ? new Date(value).toLocaleDateString(locale, { dateStyle: "medium" }) : null);
    const access = data?.access;
    // The institution's actual subscription (price paid, real length); falls back
    // to the plan's catalogue values for servers that do not send details.
    const details = data?.details;
    const catalogue = access?.plan_details;
    const plan = details || catalogue
        ? {
            name: details?.plan_name ?? catalogue?.name,
            code: details?.plan_code ?? catalogue?.code,
            billing_period: details?.billing_period ?? catalogue?.billing_period,
            price_xaf: details?.price_xaf ?? catalogue?.price_xaf,
            price_source: details?.price_source ?? "PLAN",
            duration_days: details?.duration_days ?? catalogue?.duration_days,
            plan_duration_days: details?.plan_duration_days ?? catalogue?.duration_days,
            plan_price_xaf: details?.plan_price_xaf ?? catalogue?.price_xaf,
        }
        : null;
    const state = SUBSCRIPTION_STATES[access?.state] || SUBSCRIPTION_STATES.ACTIVE;

    let progress = null;
    let daysLeft = null;
    if (data?.starts_at && data?.expires_at) {
        const start = new Date(data.starts_at).getTime();
        const end = new Date(data.expires_at).getTime();
        const now = Date.now();
        progress = end > start ? Math.min(100, Math.max(0, ((now - start) / (end - start)) * 100)) : 100;
        daysLeft = Math.ceil((end - now) / 86400000);
    }

    return (
        <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="grid gap-6 p-6 md:grid-cols-3">
                <div>
                    <h2 className="text-base font-semibold text-slate-900">{tr("Subscription")}</h2>
                    <p className="mt-1 text-sm leading-6 text-slate-500">
                        {tr("The plan this institution is on and how long it runs.")}
                    </p>
                    {action ? <div className="mt-4">{action}</div> : null}
                </div>
                <div className="md:col-span-2">
                    {loading ? (
                        <div className="h-32 animate-pulse rounded-lg bg-slate-100" />
                    ) : !plan ? (
                        <div className="rounded-lg border border-dashed border-slate-300 px-4 py-6 text-center">
                            <p className="text-sm font-medium text-slate-700">{tr("No subscription plan assigned")}</p>
                            <p className="mt-1 text-xs text-slate-500">{tr("The institution has full access until a plan is assigned.")}</p>
                        </div>
                    ) : (
                        <div className="space-y-5">
                            <div className="flex flex-wrap items-start justify-between gap-3">
                                <div>
                                    <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr("Plan")}</div>
                                    <div className="mt-0.5 flex items-center gap-2">
                                        <span className="text-xl font-bold text-slate-900">{plan.name}</span>
                                        {plan.code ? <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs text-slate-600">{plan.code}</span> : null}
                                    </div>
                                </div>
                                <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${state.tone}`}>
                                    <span className="h-1.5 w-1.5 rounded-full bg-current" aria-hidden="true" />
                                    {tr(state.label)}
                                </span>
                            </div>

                            <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                                <div className="rounded-lg bg-slate-50 px-4 py-3">
                                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr("Price")}</dt>
                                    <dd className="mt-1 text-lg font-bold text-slate-900">
                                        {plan.price_xaf == null ? "—" : `${Number(plan.price_xaf).toLocaleString(locale)} XAF`}
                                    </dd>
                                    <dd className="text-xs text-slate-500">
                                        {plan.price_source === "PAYMENT"
                                            ? tr("Amount paid for this period")
                                            : Number(plan.price_xaf) === 0 ? tr("Free: no payment required") : tr("Plan price, no payment recorded")}
                                    </dd>
                                </div>
                                <div className="rounded-lg bg-slate-50 px-4 py-3">
                                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr("Billing period")}</dt>
                                    <dd className="mt-1 text-lg font-bold text-slate-900">
                                        {plan.billing_period ? tr(BILLING_LABELS[plan.billing_period] || plan.billing_period) : "—"}
                                    </dd>
                                    <dd className="text-xs text-slate-500">{tr("Renews per plan period")}</dd>
                                </div>
                                <div className="rounded-lg bg-slate-50 px-4 py-3">
                                    <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr("Subscription length")}</dt>
                                    <dd className="mt-1 text-lg font-bold text-slate-900">
                                        {plan.duration_days == null ? "—" : `${Number(plan.duration_days).toLocaleString(locale)} ${tr("days")}`}
                                    </dd>
                                    <dd className="text-xs text-slate-500">
                                        {plan.plan_duration_days && plan.plan_duration_days !== plan.duration_days
                                            ? `${tr("Plan length")}: ${plan.plan_duration_days} ${tr("days")}`
                                            : tr("From start date to expiry")}
                                    </dd>
                                </div>
                            </dl>

                            {progress !== null ? (
                                <div>
                                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                                        <div className={`h-full rounded-full ${state.bar}`} style={{ width: `${progress}%` }} />
                                    </div>
                                    <div className="mt-1.5 text-xs text-slate-500">
                                        {daysLeft > 0
                                            ? `${daysLeft} ${tr("days remaining")}`
                                            : tr("The current period has ended.")}
                                    </div>
                                </div>
                            ) : null}

                            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                                <SubscriptionFact label={tr("Started")} value={date(data.starts_at)} />
                                <SubscriptionFact label={tr("Expires")} value={date(data.expires_at)} />
                                <SubscriptionFact label={tr("Access ends")} value={date(access.hard_block_at)} />
                                <SubscriptionFact
                                    label={tr("Downloads")}
                                    value={access.allow_downloads ? tr("Allowed") : tr("Blocked")}
                                />
                            </dl>

                            {access.message ? <Notice tone={access.state === "ACTIVE" ? "info" : "error"}>{tr(access.message)}</Notice> : null}
                        </div>
                    )}
                </div>
            </div>
        </section>
    );
}
