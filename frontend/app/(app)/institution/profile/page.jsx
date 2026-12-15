import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api/client";
import { useAuthStore } from "@/lib/store/auth";
import { useI18n } from "@/components/providers/i18n-provider";
import { LogoUploader } from "@/components/branding/logo-uploader";
import { useBranding } from "@/lib/branding";
import { useInstitutionChanged } from "@/lib/institution-live";
import { NumberingSettings } from "@/components/numbering/numbering-settings";
import {
    EMPTY_PROFILE,
    Notice,
    ProfileFields,
    ProfileHeader,
    ProfileSkeleton,
    SaveBar,
    SideCard,
    StatusPill,
    SubscriptionSection,
    profileForm,
    profilePayload,
    sameForm,
} from "@/components/institution/profile-kit";

const FORM_ID = "institution-profile-form";
const EDIT_ROLES = ["SCHOOL_ADMIN", "PRINCIPAL"];
const LOGO_ROLES = ["SCHOOL_ADMIN", "INSTITUTION_ADMIN", "PRINCIPAL"];

export default function InstitutionProfilePage() {
    const { tr } = useI18n();
    const user = useAuthStore((state) => state.user);
    const canEdit = EDIT_ROLES.includes(user?.role);
    const canEditLogo = LOGO_ROLES.includes(user?.role);
    const branding = useBranding();
    const [profile, setProfile] = useState(null);
    const [form, setForm] = useState(EMPTY_PROFILE);
    const [saved, setSaved] = useState(EMPTY_PROFILE);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [subscription, setSubscription] = useState(null);
    const [subscriptionLoading, setSubscriptionLoading] = useState(true);
    const dirty = !sameForm(form, saved);
    const dirtyRef = useRef(dirty);
    dirtyRef.current = dirty;

    const apply = (data) => {
        setProfile(data);
        const next = profileForm(data);
        setForm(next);
        setSaved(next);
    };

    const load = useCallback(async ({ quiet = false } = {}) => {
        if (!quiet)
            setLoading(true);
        try {
            const data = await api.get("/institution/profile");
            // Someone else changed the profile: refresh unless this user is mid-edit.
            if (quiet && dirtyRef.current)
                setProfile(data);
            else
                apply(data);
            setError(null);
        }
        catch (e) {
            if (!quiet)
                setError(e.message || tr("Unable to load institution profile"));
        }
        finally {
            if (!quiet)
                setLoading(false);
        }
    }, [tr]);

    const loadSubscription = useCallback(() => {
        api.get("/subscriptions/current")
            .then(setSubscription)
            .catch(() => setSubscription(null))
            .finally(() => setSubscriptionLoading(false));
    }, []);

    useEffect(() => {
        load();
        loadSubscription();
    }, [load, loadSubscription]);

    // Changes made by the platform administrator (or another tab) appear without a reload.
    useInstitutionChanged(user?.schoolId, () => {
        load({ quiet: true });
        loadSubscription();
    });

    const update = (field, value) => setForm((current) => ({ ...current, [field]: value }));

    const save = async (event) => {
        event.preventDefault();
        if (!canEdit)
            return;
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            apply(await api.patch("/institution/profile", profilePayload(form)));
            setMessage(tr("Profile saved."));
        }
        catch (e) {
            setError(e.message || tr("Unable to save institution profile"));
        }
        finally {
            setSaving(false);
        }
    };

    if (loading)
        return <ProfileSkeleton />;
    if (!profile)
        return <Notice>{error || tr("Unable to load institution profile")}</Notice>;

    return (
        <div className="mx-auto max-w-6xl space-y-6 pb-8">
            <ProfileHeader institution={profile} logoUrl={branding.logoUrl} eyebrow={tr("Institution profile")} />

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>
            {!canEdit ? <Notice tone="info">{tr("Only institution administrators can change these details.")}</Notice> : null}

            <div className="grid gap-6 lg:grid-cols-3">
                <form id={FORM_ID} onSubmit={save} className="space-y-6 lg:col-span-2">
                    <ProfileFields form={form} update={update} disabled={!canEdit} />
                </form>

                <aside className="space-y-6">
                    <SideCard
                        title={tr("Logo")}
                        description={tr("Shown in the app and printed on every document.")}
                    >
                        <LogoUploader
                            uploadPath="/institution/branding/logo"
                            removePath="/institution/branding/logo"
                            currentUrl={branding.logoUrl}
                            hasOwnLogo={branding.hasOwnLogo}
                            disabled={!canEditLogo}
                            fallbackNote={tr("The platform logo is shown until you upload your own.")}
                        />
                    </SideCard>
                    <SideCard title={tr("Overview")}>
                        <dl className="space-y-3 text-sm">
                            <div className="flex items-center justify-between gap-3">
                                <dt className="text-slate-500">{tr("Status")}</dt>
                                <dd><StatusPill status={profile.status} /></dd>
                            </div>
                            <div className="flex items-center justify-between gap-3">
                                <dt className="text-slate-500">{tr("Type")}</dt>
                                <dd className="font-medium text-slate-900">{profile.institution_type_name || tr("Not set")}</dd>
                            </div>
                            <div className="flex items-center justify-between gap-3">
                                <dt className="text-slate-500">{tr("Members")}</dt>
                                <dd className="font-medium text-slate-900">{profile.membership_count ?? 0}</dd>
                            </div>
                        </dl>
                        <p className="mt-4 text-xs leading-5 text-slate-500">
                            {tr("The type and status are managed by the platform administrator.")}
                        </p>
                    </SideCard>
                </aside>
            </div>

            <SubscriptionSection
                data={subscription}
                loading={subscriptionLoading}
                action={canEdit ? (
                    <Link href="/subscription" className="inline-flex items-center rounded-md bg-indigo-600 px-3 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-500">
                        {tr("Manage subscription")}
                    </Link>
                ) : null}
            />

            <NumberingSettings canEdit={canEditLogo} />

            <SaveBar dirty={dirty && canEdit} saving={saving} formId={FORM_ID} onDiscard={() => setForm(saved)} />
        </div>
    );
}
