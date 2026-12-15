/**
 * The signed-in user's own profile (every role): account details and the
 * preferred language. The preferred language overrides the platform default for
 * this user everywhere: screens, generated documents and emails.
 */
import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { Building2, CalendarDays, Check, Globe, Mail, Phone, ShieldCheck, UserRound } from "lucide-react";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { useI18n } from "@/components/providers/i18n-provider";
import { Notice, StatusPill } from "@/components/institution/profile-kit";
import { userInitials, userRoleText } from "@/components/layout/user-menu";

const LANGUAGES = [
    { code: "EN", name: "English", native: "English", sample: "Welcome back" },
    { code: "FR", name: "French", native: "Français", sample: "Bon retour" },
];

function formatDate(value, language) {
    if (!value)
        return "—";
    try {
        return new Intl.DateTimeFormat(language === "FR" ? "fr-FR" : "en-GB", { dateStyle: "long" }).format(new Date(value));
    }
    catch {
        return value;
    }
}

function Detail({ icon: Icon, label, value }) {
    return (
        <div className="flex items-start gap-3 py-3.5">
            <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                <Icon className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0">
                <dt className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</dt>
                <dd className="mt-0.5 break-words text-sm text-slate-900">{value || "—"}</dd>
            </div>
        </div>
    );
}

export default function ProfilePage() {
    const { tr, language, setLanguage } = useI18n();
    const { hash } = useLocation();
    const user = useAuthStore((state) => state.user);
    const [profile, setProfile] = useState(null);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [saving, setSaving] = useState(null);

    useEffect(() => {
        let alive = true;
        api.get("/auth/me/profile")
            .then((data) => alive && setProfile(data))
            .catch((e) => alive && setError(e.message || tr("Unable to load your profile")));
        return () => {
            alive = false;
        };
    }, [tr]);

    useEffect(() => {
        if (hash === "#language" && profile)
            document.getElementById("language")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }, [hash, profile]);

    const preferred = profile?.language || user?.language || language;
    const platformDefault = profile?.default_language || "FR";

    const choose = async (code) => {
        if (code === preferred || saving)
            return;
        setSaving(code);
        setError(null);
        setMessage(null);
        const previous = preferred;
        setLanguage(code); // the interface switches at once
        try {
            const result = await api.patch("/auth/me/language", { language: code });
            setProfile((current) => ({ ...(current || {}), language: result?.user?.language || code }));
            setMessage(code === "FR"
                ? "Langue enregistrée. EduSphere s'affichera en français pour vous, sur tous vos appareils."
                : "Language saved. EduSphere will be shown in English for you, on all your devices.");
        }
        catch (e) {
            setLanguage(previous);
            setError(e.message || tr("Unable to save your language"));
        }
        finally {
            setSaving(null);
        }
    };

    const name = profile?.name || user?.name;
    const memberships = profile?.memberships || [];
    const isPlatform = (profile?.user_type || user?.userType) === "PLATFORM";

    return (
        <div className="mx-auto max-w-5xl space-y-6">
            <div>
                <h1 className="text-2xl font-bold text-slate-900">{tr("My profile")}</h1>
                <p className="mt-1 text-sm text-slate-500">{tr("Your account details and how EduSphere is shown to you.")}</p>
            </div>

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>

            <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
                <div className="h-20 bg-gradient-to-r from-slate-800 via-indigo-800 to-indigo-600" />
                <div className="-mt-10 flex flex-col gap-4 px-6 pb-6 sm:flex-row sm:items-end sm:justify-between">
                    <div className="flex items-end gap-4">
                        <span className="flex h-20 w-20 items-center justify-center rounded-2xl border-4 border-white bg-indigo-100 text-2xl font-bold text-indigo-700 shadow-sm">
                            {userInitials(name)}
                        </span>
                        <div className="pb-1">
                            <h2 className="text-lg font-semibold text-slate-900">{name || "…"}</h2>
                            <p className="text-sm text-slate-500">
                                {tr(userRoleText(user))}
                                {!isPlatform && (profile?.institution_name || user?.institutionName) ? ` · ${profile?.institution_name || user?.institutionName}` : ""}
                            </p>
                        </div>
                    </div>
                    <div className="pb-1"><StatusPill status={profile?.status || "ACTIVE"} /></div>
                </div>
            </section>

            <div className="grid gap-6 lg:grid-cols-5">
                <section className="rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-3">
                    <header className="border-b border-slate-100 px-6 py-4">
                        <h2 className="text-sm font-semibold text-slate-900">{tr("Account details")}</h2>
                        <p className="mt-0.5 text-xs text-slate-500">{tr("To change these details, contact your administrator.")}</p>
                    </header>
                    <dl className="grid divide-y divide-slate-100 px-6 sm:grid-cols-2 sm:divide-y-0 sm:gap-x-6">
                        <Detail icon={UserRound} label={tr("Full name")} value={name} />
                        <Detail icon={ShieldCheck} label={tr("Role")} value={tr(userRoleText(user))} />
                        <Detail icon={Mail} label={tr("Email")} value={profile?.email} />
                        <Detail icon={Phone} label={tr("Phone")} value={profile?.phone} />
                        <Detail icon={CalendarDays} label={tr("Member since")} value={formatDate(profile?.created_at, language)} />
                        <Detail icon={Building2} label={tr("Account type")} value={tr(isPlatform ? "Platform" : "Institution")} />
                    </dl>
                    {memberships.length ? (
                        <div className="border-t border-slate-100 px-6 py-4">
                            <h3 className="text-xs font-medium uppercase tracking-wide text-slate-500">{tr("Institutions")}</h3>
                            <ul className="mt-2 space-y-2">
                                {memberships.map((membership) => (
                                    <li key={membership.id} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-sm">
                                        <span className="flex items-center gap-2 text-slate-800">
                                            <Building2 className="h-4 w-4 text-slate-400" aria-hidden="true" />
                                            {membership.school_name}
                                        </span>
                                        {membership.is_primary ? (
                                            <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">{tr("Primary")}</span>
                                        ) : null}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    ) : null}
                </section>

                <section id="language" className="scroll-mt-24 rounded-xl border border-slate-200 bg-white shadow-sm lg:col-span-2">
                    <header className="border-b border-slate-100 px-6 py-4">
                        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                            <Globe className="h-4 w-4 text-indigo-600" aria-hidden="true" />
                            {tr("Preferred language")}
                        </h2>
                        <p className="mt-0.5 text-xs leading-5 text-slate-500">
                            {tr("Used for your screens, documents and emails, whatever the platform default is.")}
                        </p>
                    </header>
                    <div className="space-y-3 px-6 py-5" role="radiogroup" aria-label={tr("Preferred language")}>
                        {LANGUAGES.map((option) => {
                            const selected = preferred === option.code;
                            return (
                                <button
                                    key={option.code}
                                    type="button"
                                    role="radio"
                                    aria-checked={selected}
                                    disabled={Boolean(saving)}
                                    onClick={() => choose(option.code)}
                                    className={`flex w-full items-center gap-4 rounded-xl border px-4 py-3 text-left transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 disabled:cursor-wait ${selected ? "border-indigo-500 bg-indigo-50/60 ring-1 ring-indigo-500" : "border-slate-200 hover:border-slate-300 hover:bg-slate-50"}`}
                                >
                                    <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${selected ? "bg-indigo-600 text-white" : "bg-slate-100 text-slate-600"}`}>
                                        {option.code}
                                    </span>
                                    <span className="min-w-0 flex-1">
                                        <span className="flex items-center gap-2 text-sm font-medium text-slate-900">
                                            <span translate="no">{option.native}</span>
                                            {platformDefault === option.code ? (
                                                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">{tr("Platform default")}</span>
                                            ) : null}
                                        </span>
                                        <span className="block text-xs text-slate-500" translate="no">“{option.sample}”</span>
                                    </span>
                                    {saving === option.code ? (
                                        <span className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" aria-hidden="true" />
                                    ) : selected ? (
                                        <Check className="h-5 w-5 text-indigo-600" aria-hidden="true" />
                                    ) : null}
                                </button>
                            );
                        })}
                        <p className="pt-1 text-xs leading-5 text-slate-500">
                            {preferred === platformDefault
                                ? tr("You are using the platform default language.")
                                : tr("Your choice replaces the platform default for your account only.")}
                        </p>
                    </div>
                </section>
            </div>
        </div>
    );
}
