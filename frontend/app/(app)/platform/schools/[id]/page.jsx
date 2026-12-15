import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Download, Upload } from "lucide-react";
import { api, apiUrl } from "@/lib/api/client";
import { useI18n } from "@/components/providers/i18n-provider";
import { Button } from "@/components/ui/button";
import { LogoUploader } from "@/components/branding/logo-uploader";
import { InstitutionNumberingCard } from "@/components/numbering/platform-numbering";
import { TenantChangeGuard } from "@/components/layout/tenant-scope";
import { useInstitutionChanged } from "@/lib/institution-live";
import {
    EMPTY_PROFILE,
    Field,
    Notice,
    ProfileFields,
    ProfileHeader,
    ProfileSection,
    ProfileSkeleton,
    SaveBar,
    SideCard,
    SubscriptionSection,
    Toggle,
    inputClass,
    profileForm,
    profilePayload,
    sameForm,
} from "@/components/institution/profile-kit";

const FORM_ID = "platform-institution-form";
const STATUSES = ["ACTIVE", "INACTIVE", "SUSPENDED", "CLOSED"];

const toForm = (data) => ({
    ...profileForm(data),
    status: data.status || "ACTIVE",
    institution_type_id: data.institution_type_id ? String(data.institution_type_id) : "",
});

export default function PlatformInstitutionDetailPage() {
    const { tr } = useI18n();
    const params = useParams();
    const schoolId = params?.id;
    const [institution, setInstitution] = useState(null);
    const [logo, setLogo] = useState(null);
    const [types, setTypes] = useState([]);
    const [form, setForm] = useState({ ...EMPTY_PROFILE, status: "ACTIVE", institution_type_id: "" });
    const [saved, setSaved] = useState(form);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);
    const [error, setError] = useState(null);
    const [message, setMessage] = useState(null);
    const [notesFeature, setNotesFeature] = useState(null);
    const [notesSaving, setNotesSaving] = useState(false);
    const [templateBusy, setTemplateBusy] = useState(false);
    const [templateSummary, setTemplateSummary] = useState(null);
    const [subscription, setSubscription] = useState(null);
    const [subscriptionLoading, setSubscriptionLoading] = useState(true);
    const fileInputRef = useRef(null);
    const dirty = !sameForm(form, saved);
    const dirtyRef = useRef(dirty);
    dirtyRef.current = dirty;

    const apply = (data) => {
        setInstitution(data);
        const next = toForm(data);
        setForm(next);
        setSaved(next);
    };

    const loadLogo = useCallback(() => {
        if (!schoolId)
            return;
        api.get(`/branding/schools/${schoolId}`).then(setLogo).catch(() => setLogo(null));
    }, [schoolId]);

    const load = useCallback(async ({ quiet = false } = {}) => {
        if (!schoolId)
            return;
        if (!quiet)
            setLoading(true);
        try {
            const [institutionData, typeData, notesData] = await Promise.all([
                api.get(`/platform/institutions/${schoolId}`),
                api.get("/platform/institution-types"),
                api.get(`/platform/institutions/${schoolId}/features/teacher_notes`).catch(() => null),
            ]);
            // Changed elsewhere (by the institution or another tab): keep any edit in progress.
            if (quiet && dirtyRef.current)
                setInstitution(institutionData);
            else
                apply(institutionData);
            setTypes(typeData);
            setNotesFeature(notesData);
            setError(null);
        }
        catch (e) {
            if (!quiet)
                setError(e.message || tr("Unable to load institution"));
        }
        finally {
            if (!quiet)
                setLoading(false);
        }
    }, [schoolId, tr]);

    const loadSubscription = useCallback(() => {
        if (!schoolId)
            return;
        api.get(`/platform/institutions/${schoolId}/subscription`)
            .then(setSubscription)
            .catch(() => setSubscription(null))
            .finally(() => setSubscriptionLoading(false));
    }, [schoolId]);

    useEffect(() => {
        load();
        loadLogo();
        loadSubscription();
    }, [load, loadLogo, loadSubscription]);

    useInstitutionChanged(schoolId, () => {
        load({ quiet: true });
        loadLogo();
        loadSubscription();
    });

    const update = (field, value) => setForm((current) => ({ ...current, [field]: value }));

    const save = async (event) => {
        event.preventDefault();
        setSaving(true);
        setError(null);
        setMessage(null);
        try {
            const updated = await api.patch(`/platform/institutions/${schoolId}`, {
                ...profilePayload(form),
                status: form.status,
                institution_type_id: form.institution_type_id ? Number(form.institution_type_id) : null,
            });
            apply(updated);
            setMessage(tr("Institution saved."));
        }
        catch (e) {
            setError(e.message || tr("Unable to save institution"));
        }
        finally {
            setSaving(false);
        }
    };

    const isUniversity = ["HIGHER_EDUCATION", "UNIVERSITY"].includes(institution?.institution_type_code || "");

    const setClassNotes = async (enabled) => {
        setNotesSaving(true);
        setError(null);
        setMessage(null);
        try {
            setNotesFeature(await api.put(`/platform/institutions/${schoolId}/features/teacher_notes`, { enabled }));
            setMessage(enabled ? tr("Class notes are enabled for this institution.") : tr("Class notes are disabled for this institution."));
        }
        catch (e) {
            setError(e.message || tr("Unable to update class notes"));
        }
        finally {
            setNotesSaving(false);
        }
    };

    const downloadTemplate = async () => {
        try {
            await api.download(`/curriculum/template?school_id=${schoolId}`, isUniversity ? "university_course_template.xlsx" : "gce_course_import_template.xlsx");
        }
        catch (e) {
            setError(e.message || tr("Unable to download template"));
        }
    };

    const uploadTemplate = async (event) => {
        const file = event.target.files?.[0];
        if (!file)
            return;
        setTemplateBusy(true);
        setTemplateSummary(null);
        try {
            const body = new FormData();
            body.append("file", file);
            const result = await api.upload(`/curriculum/upload?school_id=${schoolId}`, body);
            setTemplateSummary([
                `${tr("Courses")}: ${result.courses_created} / ${result.courses_updated}`,
                `${tr("Subjects")}: ${result.subjects_created} / ${result.subjects_updated}`,
                `${tr("Offerings")}: ${result.offerings_created} / ${result.offerings_updated}`,
                `${tr("Skipped rows")}: ${result.skipped_rows}`,
            ]);
            setError(null);
        }
        catch (e) {
            setError(e.message || tr("Unable to upload template"));
        }
        finally {
            setTemplateBusy(false);
            event.target.value = "";
        }
    };

    const back = (
        <Link href="/platform/schools" className="inline-flex items-center gap-1 text-sm font-medium text-indigo-600 hover:text-indigo-500">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" /> {tr("Back to institutions")}
        </Link>
    );

    if (loading)
        return <ProfileSkeleton />;
    if (!institution)
        return <div className="space-y-4">{back}<Notice>{error || tr("Institution not found")}</Notice></div>;

    return (
        <div className="mx-auto max-w-6xl space-y-6 pb-8">
            <ProfileHeader
                institution={institution}
                logoUrl={apiUrl(logo?.logo_url)}
                back={back}
                eyebrow={`${tr("Institution")} #${institution.id}`}
            />

            <Notice>{error}</Notice>
            <Notice tone="success">{message}</Notice>

            {/* Everything below changes this institution, so it is editable only
                while the platform administrator works in its scope. */}
            <TenantChangeGuard schoolId={institution.id} schoolName={institution.name}>
                <div className="space-y-6">
                    <div className="grid gap-6 lg:grid-cols-3">
                        <form id={FORM_ID} onSubmit={save} className="space-y-6 lg:col-span-2">
                            <ProfileSection
                                title={tr("Administration")}
                                description={tr("Set by the platform: the institution cannot change these.")}
                            >
                                <Field label={tr("Type")} htmlFor="platform-type">
                                    <select id="platform-type" className={inputClass} value={form.institution_type_id} onChange={(e) => update("institution_type_id", e.target.value)}>
                                        <option value="">{tr("Not set")}</option>
                                        {types.map((type) => (
                                            <option key={type.id} value={type.id}>
                                                {type.name}{type.status !== "ACTIVE" ? ` (${tr("inactive")})` : ""}
                                            </option>
                                        ))}
                                    </select>
                                </Field>
                                <Field label={tr("Status")} htmlFor="platform-status" hint={tr("Members of an institution that is not active cannot sign in.")}>
                                    <select id="platform-status" className={inputClass} value={form.status} onChange={(e) => update("status", e.target.value)}>
                                        {STATUSES.map((status) => (
                                            <option key={status} value={status}>{tr(status.charAt(0) + status.slice(1).toLowerCase())}</option>
                                        ))}
                                    </select>
                                </Field>
                            </ProfileSection>
                            <ProfileFields form={form} update={update} />
                        </form>

                        <aside className="space-y-6">
                            <SideCard title={tr("Logo")} description={tr("Shown in the institution's app and printed on its documents.")}>
                                <LogoUploader
                                    uploadPath={`/platform/branding/schools/${schoolId}/logo`}
                                    removePath={`/platform/branding/schools/${schoolId}/logo`}
                                    currentUrl={apiUrl(logo?.logo_url)}
                                    hasOwnLogo={Boolean(logo?.has_own_logo)}
                                    fallbackNote={tr("The platform logo is shown until the institution uploads its own.")}
                                    onChanged={loadLogo}
                                />
                            </SideCard>

                            <SideCard
                                title={tr("Class notes")}
                                description={notesFeature?.university_default
                                    ? tr("University institutions have class notes enabled unless you turn them off here.")
                                    : tr("Teachers cannot upload class notes until this is turned on.")}
                            >
                                <div className="flex items-center justify-between gap-3">
                                    <span className="text-sm font-medium text-slate-700">
                                        {notesFeature?.enabled ? tr("Enabled") : tr("Disabled")}
                                    </span>
                                    <Toggle
                                        checked={Boolean(notesFeature?.enabled)}
                                        disabled={notesSaving || !notesFeature}
                                        onChange={setClassNotes}
                                        label={tr("Class notes")}
                                    />
                                </div>
                            </SideCard>

                            <SideCard
                                title={tr("Courses & subjects")}
                                description={isUniversity
                                    ? tr("Standard university structure for this institution.")
                                    : tr("GCE template with 2nd cycle course offerings.")}
                            >
                                <div className="flex flex-wrap gap-2">
                                    <Button type="button" variant="outline" size="sm" onClick={downloadTemplate}>
                                        <Download className="mr-1.5 h-4 w-4" aria-hidden="true" /> {tr("Download template")}
                                    </Button>
                                    <Button type="button" variant="outline" size="sm" disabled={templateBusy} onClick={() => fileInputRef.current?.click()}>
                                        <Upload className="mr-1.5 h-4 w-4" aria-hidden="true" /> {templateBusy ? tr("Uploading…") : tr("Upload template")}
                                    </Button>
                                    <input
                                        ref={fileInputRef}
                                        type="file"
                                        accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                                        className="hidden"
                                        onChange={uploadTemplate}
                                    />
                                </div>
                                {templateSummary ? (
                                    <ul className="mt-3 space-y-1 rounded-md bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
                                        {templateSummary.map((line) => <li key={line}>{line}</li>)}
                                        <li className="text-emerald-700/80">{tr("created / updated")}</li>
                                    </ul>
                                ) : null}
                            </SideCard>
                        </aside>
                    </div>

                    <SubscriptionSection
                        data={subscription}
                        loading={subscriptionLoading}
                        action={(
                            <Link href="/platform/subscriptions" className="inline-flex items-center rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50">
                                {tr("Adjust in Subscriptions")}
                            </Link>
                        )}
                    />

                    <InstitutionNumberingCard schoolId={schoolId} />

                    <SaveBar dirty={dirty} saving={saving} formId={FORM_ID} onDiscard={() => setForm(saved)} />
                </div>
            </TenantChangeGuard>
        </div>
    );
}
