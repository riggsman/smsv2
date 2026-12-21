import { lazy, Suspense, useEffect, useState } from "react";
import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useAuthStore } from "@/lib/store/auth";
import AppLoading from "@/app/(app)/loading.jsx";
import AppLayout from "@/app/(app)/layout.jsx";
import PortalLayout from "@/app/(app)/portal/layout.jsx";
import ProprietorLayout from "@/app/(app)/proprietor/layout.jsx";

const HomePage = lazy(() => import("@/app/page.jsx"));
const LoginPage = lazy(() => import("@/app/(auth)/login/page.jsx"));
const RegisterPage = lazy(() => import("@/app/(auth)/register/page.jsx"));
const VerifyDocumentPage = lazy(() => import("@/app/verify/page.jsx"));
const PublicApplyPage = lazy(() => import("@/app/apply/page.jsx"));
const ApplicationsPage = lazy(() => import("@/app/(app)/admission/applications/page.jsx"));
const LibraryPage = lazy(() => import("@/app/(app)/library/page.jsx"));
const DocumentsPage = lazy(() => import("@/app/(app)/documents/page.jsx"));
const DashboardPage = lazy(() => import("@/app/(app)/dashboard/page.jsx"));
const AcademicPage = lazy(() => import("@/app/(app)/academic/page.jsx"));
const AcademicsPage = lazy(() => import("@/app/(app)/academics/page.jsx"));
const TermLocksPage = lazy(() => import("@/app/(app)/academics/term-locks/page.jsx"));
const AdmissionPage = lazy(() => import("@/app/(app)/admission/page.jsx"));
const AttendancePage = lazy(() => import("@/app/(app)/attendance/page.jsx"));
const AuditPage = lazy(() => import("@/app/(app)/audit/page.jsx"));
const CashPaymentsPage = lazy(() => import("@/app/(app)/fees/cash-payments/page.jsx"));
const InvoicesPage = lazy(() => import("@/app/(app)/fees/invoices/page.jsx"));
const FeeStructuresPage = lazy(() => import("@/app/(app)/fees/structures/page.jsx"));
const InstitutionFeaturesPage = lazy(() => import("@/app/(app)/institution/features/page.jsx"));
const MembershipsPage = lazy(() => import("@/app/(app)/institution/memberships/page.jsx"));
const InstitutionPermissionsPage = lazy(() => import("@/app/(app)/institution/permissions/page.jsx"));
const InstitutionProfilePage = lazy(() => import("@/app/(app)/institution/profile/page.jsx"));
const MyProfilePage = lazy(() => import("@/app/(app)/profile/page.jsx"));
const InstitutionRolesPage = lazy(() => import("@/app/(app)/institution/roles/page.jsx"));
const InstitutionSettingsPage = lazy(() => import("@/app/(app)/institution/settings/page.jsx"));
const NotificationSendPage = lazy(() => import("@/app/(app)/notifications/send/page.jsx"));
const NotificationSettingsPage = lazy(() => import("@/app/(app)/notifications/settings/page.jsx"));
const NotificationTemplatesPage = lazy(() => import("@/app/(app)/notifications/templates/page.jsx"));
const ParentPage = lazy(() => import("@/app/(app)/parent/page.jsx"));
const AcademicCalendarPage = lazy(() => import("@/app/(app)/platform/academic-calendar/page.jsx"));
const PlatformAuthorizationPage = lazy(() => import("@/app/(app)/platform/authorization/page.jsx"));
const PlatformConfigurationPage = lazy(() => import("@/app/(app)/platform/configuration/page.jsx"));
const InstitutionTypesPage = lazy(() => import("@/app/(app)/platform/institution-types/page.jsx"));
const ClassSectionsPage = lazy(() => import("@/app/(app)/platform/class-sections/page.jsx"));
const ClassFormsPage = lazy(() => import("@/app/(app)/platform/class-forms/page.jsx"));
const InvitationsPage = lazy(() => import("@/app/(app)/platform/invitations/page.jsx"));
const PlatformModulesPage = lazy(() => import("@/app/(app)/platform/modules/page.jsx"));
const PlatformFeaturesPage = lazy(() => import("@/app/(app)/platform/features/page.jsx"));
const PlatformBackupsPage = lazy(() => import("@/app/(app)/platform/backups/page.jsx"));
const PlatformNotificationsPage = lazy(() => import("@/app/(app)/platform/notifications/page.jsx"));
const PlatformPermissionsPage = lazy(() => import("@/app/(app)/platform/permissions/page.jsx"));
const PlatformRolesPage = lazy(() => import("@/app/(app)/platform/roles/page.jsx"));
const SchoolPage = lazy(() => import("@/app/(app)/platform/schools/[id]/page.jsx"));
const SchoolsPage = lazy(() => import("@/app/(app)/platform/schools/page.jsx"));
const PlatformTimetablesPage = lazy(() => import("@/app/(app)/platform/timetables/page.jsx"));
const PlatformSubscriptionsPage = lazy(() => import("@/app/(app)/platform/subscriptions/page.jsx"));
const ApprovalsPage = lazy(() => import("@/app/(app)/principal/approvals/page.jsx"));
const PromotionPage = lazy(() => import("@/app/(app)/promotion/page.jsx"));
const ProprietorAcademicsPage = lazy(() => import("@/app/(app)/proprietor/academics/page.jsx"));
const ProprietorAdmissionsPage = lazy(() => import("@/app/(app)/proprietor/admissions/page.jsx"));
const ProprietorAlertsPage = lazy(() => import("@/app/(app)/proprietor/alerts/page.jsx"));
const ProprietorAuditPage = lazy(() => import("@/app/(app)/proprietor/audit/page.jsx"));
const ProprietorClassesPage = lazy(() => import("@/app/(app)/proprietor/classes/page.jsx"));
const ProprietorFinancePage = lazy(() => import("@/app/(app)/proprietor/finance/page.jsx"));
const ProprietorInventoryPage = lazy(() => import("@/app/(app)/proprietor/inventory/page.jsx"));
const ProprietorHomePage = lazy(() => import("@/app/(app)/proprietor/page.jsx"));
const ProprietorReportsPage = lazy(() => import("@/app/(app)/proprietor/reports/page.jsx"));
const ProprietorSettingsPage = lazy(() => import("@/app/(app)/proprietor/settings/page.jsx"));
const ProprietorStaffPage = lazy(() => import("@/app/(app)/proprietor/staff/page.jsx"));
const ProprietorStudentsPage = lazy(() => import("@/app/(app)/proprietor/students/page.jsx"));
const PortalSectionPage = lazy(() => import("@/app/(app)/portal/[section]/page.jsx"));
const PortalHomePage = lazy(() => import("@/app/(app)/portal/page.jsx"));
const ReportCardsPage = lazy(() => import("@/app/(app)/report-cards/page.jsx"));
const AttendanceReportsPage = lazy(() => import("@/app/(app)/reports/attendance/page.jsx"));
const ReportsPage = lazy(() => import("@/app/(app)/reports/page.jsx"));
const PerformancePage = lazy(() => import("@/app/(app)/student/performance/page.jsx"));
const SubscriptionPage = lazy(() => import("@/app/(app)/subscription/page.jsx"));
const MarksPage = lazy(() => import("@/app/(app)/teacher/marks/page.jsx"));
const TeachersPage = lazy(() => import("@/app/(app)/teachers/page.jsx"));
const TimetablePage = lazy(() => import("@/app/(app)/timetable/personal/page.jsx"));
const TimetableSchedulePage = lazy(() => import("@/app/(app)/timetable/schedule/page.jsx"));
const TranscriptsPage = lazy(() => import("@/app/(app)/transcripts/page.jsx"));
const EnrollmentsPage = lazy(() => import("@/app/(app)/university/enrollments/page.jsx"));
const UniversityCoursesPage = lazy(() => import("@/app/(app)/university/courses/page.jsx"));
const ResultsApprovalPage = lazy(() => import("@/app/(app)/university/results-approval/page.jsx"));

function RequireAuth() {
  const token = useAuthStore((state) => state.accessToken);
  const [ready, setReady] = useState(() => useAuthStore.persist.hasHydrated());

  useEffect(() => {
    if (useAuthStore.persist.hasHydrated()) {
      setReady(true);
      return undefined;
    }
    return useAuthStore.persist.onFinishHydration(() => setReady(true));
  }, []);

  if (!ready) return <AppLoading />;
  if (!token) return <Navigate to="/login" replace />;
  return <Outlet />;
}

function Frame({ layout: Layout }) {
  return (
    <Layout>
      <Suspense fallback={<AppLoading />}>
        <Outlet />
      </Suspense>
    </Layout>
  );
}

export default function AppRoutes() {
  return (
    <Suspense fallback={<AppLoading />}>
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      {/* Public: opened by the QR code on generated documents. */}
      <Route path="/:tenantCode/verify/:token" element={<VerifyDocumentPage />} />
      {/* Public: online admission application for one school. */}
      <Route path="/apply/:tenantCode" element={<PublicApplyPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Frame layout={AppLayout} />}>
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/profile" element={<MyProfilePage />} />
          <Route path="/academic" element={<AcademicPage />} />
          <Route path="/academics" element={<AcademicsPage />} />
          <Route path="/academics/term-locks" element={<TermLocksPage />} />
          <Route path="/admission" element={<AdmissionPage />} />
          <Route path="/admission/applications" element={<ApplicationsPage />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/attendance" element={<AttendancePage />} />
          <Route path="/audit" element={<AuditPage />} />
          <Route path="/fees/cash-payments" element={<CashPaymentsPage />} />
          <Route path="/fees/invoices" element={<InvoicesPage />} />
          <Route path="/fees/structures" element={<FeeStructuresPage />} />
          <Route path="/institution/features" element={<InstitutionFeaturesPage />} />
          <Route path="/institution/memberships" element={<MembershipsPage />} />
          <Route path="/institution/permissions" element={<InstitutionPermissionsPage />} />
          <Route path="/institution/profile" element={<InstitutionProfilePage />} />
          <Route path="/institution/roles" element={<InstitutionRolesPage />} />
          <Route path="/institution/settings" element={<InstitutionSettingsPage />} />
          <Route path="/notifications/send" element={<NotificationSendPage />} />
          <Route path="/notifications/settings" element={<NotificationSettingsPage />} />
          <Route path="/notifications/templates" element={<NotificationTemplatesPage />} />
          <Route path="/parent" element={<ParentPage />} />
          <Route path="/platform/academic-calendar" element={<AcademicCalendarPage />} />
          <Route path="/platform/authorization" element={<PlatformAuthorizationPage />} />
          <Route path="/platform/configuration" element={<PlatformConfigurationPage />} />
          <Route path="/platform/institution-types" element={<InstitutionTypesPage />} />
          <Route path="/platform/class-sections" element={<ClassSectionsPage />} />
          <Route path="/platform/class-forms" element={<ClassFormsPage />} />
          <Route path="/platform/invitations" element={<InvitationsPage />} />
          <Route path="/platform/modules" element={<PlatformModulesPage />} />
          <Route path="/platform/features" element={<PlatformFeaturesPage />} />
          <Route path="/platform/backups" element={<PlatformBackupsPage />} />
          <Route path="/platform/notifications" element={<PlatformNotificationsPage />} />
          <Route path="/platform/permissions" element={<PlatformPermissionsPage />} />
          <Route path="/platform/roles" element={<PlatformRolesPage />} />
          <Route path="/platform/schools" element={<SchoolsPage />} />
          <Route path="/platform/schools/:id" element={<SchoolPage />} />
          <Route path="/platform/schools/:id/timetable" element={<PlatformTimetablesPage />} />
          <Route path="/platform/timetables" element={<PlatformTimetablesPage />} />
          <Route path="/platform/subscriptions" element={<PlatformSubscriptionsPage />} />
          <Route path="/principal/approvals" element={<ApprovalsPage />} />
          <Route path="/promotion" element={<PromotionPage />} />
          <Route path="/report-cards" element={<ReportCardsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/reports/attendance" element={<AttendanceReportsPage />} />
          <Route path="/student/performance" element={<PerformancePage />} />
          <Route path="/subscription" element={<SubscriptionPage />} />
          <Route path="/teacher/marks" element={<MarksPage />} />
          <Route path="/teachers" element={<TeachersPage />} />
          <Route path="/timetable/personal" element={<TimetablePage />} />
          <Route path="/timetable/schedule" element={<TimetableSchedulePage />} />
          <Route path="/transcripts" element={<TranscriptsPage />} />
          <Route path="/documents" element={<DocumentsPage />} />
          <Route path="/university/enrollments" element={<EnrollmentsPage />} />
          <Route path="/university/courses" element={<UniversityCoursesPage />} />
          <Route path="/university/results-approval" element={<ResultsApprovalPage />} />
          <Route element={<Frame layout={PortalLayout} />}>
            <Route path="/portal" element={<PortalHomePage />} />
            <Route path="/portal/:section" element={<PortalSectionPage />} />
          </Route>
          <Route element={<Frame layout={ProprietorLayout} />}>
            <Route path="/proprietor" element={<ProprietorHomePage />} />
            <Route path="/proprietor/academics" element={<ProprietorAcademicsPage />} />
            <Route path="/proprietor/admissions" element={<ProprietorAdmissionsPage />} />
            <Route path="/proprietor/alerts" element={<ProprietorAlertsPage />} />
            <Route path="/proprietor/audit" element={<ProprietorAuditPage />} />
            <Route path="/proprietor/classes" element={<ProprietorClassesPage />} />
            <Route path="/proprietor/finance" element={<ProprietorFinancePage />} />
            <Route path="/proprietor/inventory" element={<ProprietorInventoryPage />} />
            <Route path="/proprietor/reports" element={<ProprietorReportsPage />} />
            <Route path="/proprietor/settings" element={<ProprietorSettingsPage />} />
            <Route path="/proprietor/staff" element={<ProprietorStaffPage />} />
            <Route path="/proprietor/students" element={<ProprietorStudentsPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </Suspense>
  );
}
