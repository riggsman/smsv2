import { z } from "zod";
export const registerSchema = z.object({
    schoolName: z.string().min(2, "School name required"),
    section: z.enum(["FR", "EN", "BILINGUAL"]),
    city: z.string().optional(),
    institutionTypeCode: z.enum([
        "PRIMARY",
        "SECONDARY",
        "TECHNICAL_VOCATIONAL",
        "HIGHER_EDUCATION",
    ]),
    adminName: z.string().min(2, "Admin name required"),
    adminPhone: z.string().min(8, "Phone required"),
    adminEmail: z.string().email().optional().or(z.literal("")),
    password: z.string().min(8, "Password must be at least 8 characters"),
    language: z.enum(["FR", "EN"]),
});
export const loginSchema = z.object({
    identifier: z.string().min(1, "Phone or email required"),
    password: z.string().min(1, "Password required"),
    language: z.enum(["FR", "EN"]),
});
export const classSchema = z.object({
    name: z.string().min(1, "Form required"),
    section: z.string().min(1, "Section required"),
    level: z.enum(["PRIMARY", "SECONDARY", "UNIVERSITY"]),
    cycle: z.string().min(1, "Cycle required"),
});
export const streamSchema = z.object({
    name: z.string().min(1, "Stream name required"),
    capacity: z.coerce.number().int().min(1, "Capacity required").default(45),
});
export const classroomSchema = z.object({
    name: z.string().min(1, "Classroom name required"),
    capacity: z.coerce.number().int().min(1, "Capacity required").default(45),
    block: z.string().optional(),
});
export const teacherSchema = z.object({
    name: z.string().min(2, "Name required"),
    phone: z.string().min(8, "Phone required"),
    email: z.string().email("Enter a valid email").optional().or(z.literal("")),
    address: z.string().optional(),
    role_id: z.coerce.number().int().positive("Role required"),
    specialty: z.string().min(1, "Specialty required"),
    status: z.enum(["ACTIVE", "INACTIVE"]).default("ACTIVE"),
});
export const teacherUpdateSchema = z.object({
    specialty: z.string().optional(),
    status: z.enum(["ACTIVE", "INACTIVE"]).optional(),
});
export const teacherAssignmentSchema = z.object({
    academicYear: z.string().min(1),
    teacherId: z.number().int(),
    subjectId: z.number().int(),
    classId: z.number().int(),
    streamId: z.number().int(),
});
export const teacherAssignmentUpdateSchema = z.object({
    subjectId: z.number().int().optional(),
    classId: z.number().int().optional(),
    streamId: z.number().int().optional(),
});
export const formMasterSchema = z.object({
    academicYear: z.string().min(1),
    classId: z.number().int(),
    streamId: z.number().int(),
    teacherId: z.number().int(),
});
export const formMasterUpdateSchema = z.object({
    teacherId: z.number().int().optional(),
});
export const subjectSchema = z.object({
    name: z.string().min(1, "Subject name required"),
    code: z.string().optional(),
    cycle: z.string().optional(),
    credits: z.coerce.number().int().min(0, "Credits must be 0 or more").max(12, "Credits must be 12 or less").default(1),
    coefficient: z.coerce.number().gt(0, "Coefficient must be more than 0").max(20, "Coefficient must be 20 or less").default(1),
});
// Field names match the backend API exactly (snake_case).
export const assessmentSchema = z.object({
    academic_year: z.string().regex(/^\d{4}-\d{4}$/, "Use YYYY-YYYY"),
    class_id: z.number().int(),
    stream_id: z.number().int(),
    subject_id: z.number().int(),
    term: z.number().int().min(1).max(3),
    sequence: z.number().int().min(1).max(6).optional(),
    type: z.enum(["SEQUENCE", "EXAM", "CA"]),
    date: z.string().min(10, "Date required"),
    max_mark: z.number().positive(),
});
export const gradeSchema = z.object({
    assessment_id: z.number().int(),
    student_id: z.number().int(),
    mark: z.number().min(0),
    max_mark: z.number().positive(),
});
export const feeStructureSchema = z.object({
    academicYear: z.string().min(1),
    classId: z.number().int(),
    feeType: z.enum(["TUITION", "REGISTRATION", "UNIFORM", "PTA", "OTHER"]),
    amount: z.number().positive(),
    description: z.string().optional(),
});
export const cashPaymentSchema = z.object({
    invoiceId: z.number().int(),
    amount: z.number().positive(),
    method: z.enum(["CASH", "BANK"]),
    receivedAt: z.string(),
    notes: z.string().optional(),
});
export const momoInitiateSchema = z.object({
    invoiceId: z.number().int(),
    amount: z.number().positive(),
    provider: z.enum(["MTN", "ORANGE"]),
    phoneNumber: z.string().min(8),
    idempotencyKey: z.string().uuid(),
});
export const enrollmentSchema = z.object({
    studentId: z.number().int(),
    academicYear: z.string().min(1),
    classId: z.number().int(),
    streamId: z.number().int(),
    track: z.string().optional(),
    series: z.string().optional(),
});
export const attendanceSchema = z.object({
    academicYear: z.string().min(1),
    studentId: z.number().int(),
    classId: z.number().int(),
    streamId: z.number().int(),
    subjectId: z.number().int(),
    teacherId: z.number().int(),
    date: z.string().datetime(),
    status: z.enum(["PRESENT", "ABSENT", "LATE", "EXCUSED"]),
    reason: z.string().optional(),
});
export const registrationRequestSchema = z.object({
    schoolName: z.string().min(2, "School name required"),
    section: z.enum(["FR", "EN", "BILINGUAL"]),
    city: z.string().optional(),
    institutionTypeCode: z.enum([
        "PRIMARY",
        "SECONDARY",
        "TECHNICAL_VOCATIONAL",
        "HIGHER_EDUCATION",
    ]),
    adminName: z.string().min(2, "Admin name required"),
    email: z.string().email("A valid email is required"),
    whatsapp: z.string().min(8, "WhatsApp number required"),
    message: z.string().max(2000).optional(),
    language: z.enum(["FR", "EN"]),
});
export const invitationAcceptSchema = z.object({
    password: z.string().min(8, "Password must be at least 8 characters"),
    language: z.enum(["FR", "EN"]),
});
// Creating the institution from an invitation: the registration request's
// details come pre-filled and stay editable; the email is fixed by the
// invitation and the institution code is generated by the server.
export const invitationRegisterSchema = registrationRequestSchema
    .omit({ message: true, email: true })
    .extend({
        institutionTypeCode: z.string().min(1, "Institution type required"),
        password: z.string().min(8, "Password must be at least 8 characters"),
        confirmPassword: z.string(),
    })
    .refine((values) => values.password === values.confirmPassword, {
        message: "Passwords do not match",
        path: ["confirmPassword"],
    });
export const studentSchema = z.object({
    name: z.string().min(2, "Student name required"),
    dob: z.string().optional(),
    gender: z.enum(["M", "F", "OTHER"]).optional(),
});
export const parentLinkSchema = z.object({
    parentId: z.number().int(),
    studentId: z.number().int(),
    relationship: z.enum(["FATHER", "MOTHER", "GUARDIAN", "OTHER"]),
});
export const admissionWizardSchema = z.object({
    studentName: z.string().min(2, "Student name required"),
    dob: z.string().optional(),
    gender: z.enum(["M", "F", "OTHER"]).optional(),
    academicYear: z.string().min(1),
    classId: z.number().int(),
    streamId: z.number().int(),
    track: z.string().optional(),
    series: z.string().optional(),
    parentId: z.number().int().optional(),
    relationship: z.string().optional(),
});
export const remarkRuleSchema = z.object({
    level: z.enum(["PRIMARY", "SECONDARY", "UNIVERSITY"]),
    system: z.enum(["/20", "/100", "GPA"]),
    min_mark: z.number(),
    max_mark: z.number(),
    grade: z.string().min(1),
    grade_point: z.number().min(0).max(4.5).optional(),
    mention_fr: z.string().optional(),
    mention_en: z.string().optional(),
    remark_fr: z.string().optional(),
    remark_en: z.string().optional(),
});
export const timetableSettingsSchema = z.object({
    academicYear: z.string().min(1),
    schoolDays: z.array(z.number().int().min(1).max(5)).default([1, 2, 3, 4, 5]),
    periodsPerDay: z.number().int().min(1).default(7),
    startTime: z.string().default("08:00"),
    endTime: z.string().default("15:30"),
    breakTime: z.string().optional(),
    lunchTime: z.string().optional(),
});
export const notificationSettingsSchema = z.object({
    school_id: z.number().int(),
    mode: z.enum(["ordered_fallback", "broadcast"]).default("ordered_fallback"),
    channel_order: z.array(z.string()).default(["whatsapp", "sms", "email", "inapp"]),
    activated_channels: z.array(z.string()).default(["sms", "inapp"]),
    whatsapp_enabled: z.boolean().default(false),
    sms_enabled: z.boolean().default(true),
    email_enabled: z.boolean().default(false),
    inapp_enabled: z.boolean().default(true),
});
export const notificationTemplateSchema = z.object({
    school_id: z.number().int(),
    event_type: z.string().min(1),
    channel: z.enum(["whatsapp", "sms", "email", "inapp"]),
    language: z.enum(["FR", "EN"]).default("FR"),
    template_text: z.string().min(1),
    is_active: z.boolean().default(true),
});
export const notificationSendSchema = z.object({
    event_type: z.string().min(1),
    recipients: z.array(z.object({
        type: z.string(),
        id: z.number().int().optional(),
        phone: z.string().optional(),
        email: z.string().optional(),
    })),
    variables: z.record(z.string(), z.any()).optional(),
    mode: z.enum(["ordered_fallback", "broadcast"]).optional(),
    priority: z.enum(["low", "normal", "high"]).default("normal"),
});
export const promotionRuleSchema = z.object({
    academic_year: z.string().min(1),
    level: z.string().min(1),
    class_from: z.string().min(1),
    min_average: z.number().min(0).max(20),
    max_failed_subjects: z.number().int().min(0),
    min_attendance: z.number().min(0).max(100),
    fees_must_be_paid: z.boolean().default(false),
    exam_required: z.string().optional(),
    repeat_limit: z.number().int().min(0).default(2),
});
export const promotionRunSchema = z.object({
    year_from: z.string().min(1),
    year_to: z.string().min(1),
});
export const promotionResultAdjustSchema = z.object({
    decision: z.enum(["PROMOTED", "REPEAT", "COUNCIL", "BLOCKED", "GRADUATED"]),
    reason: z.string().optional(),
});
export const trackChoiceSchema = z.object({
    student_id: z.number().int(),
    year_from: z.string().min(1),
    year_to: z.string().min(1),
    track: z.string().min(1),
    series: z.string().optional(),
});
export const reportCardGenerateSchema = z.object({
    academic_year: z.string().min(1),
    term: z.number().int().min(1).max(3),
    class_id: z.number().int().optional(),
    stream_id: z.number().int().optional(),
});
export const reportCardPublishSchema = z.object({
    report_card_id: z.number().int(),
});
export const absenceJustifySchema = z.object({
    student_attendance_id: z.number().int(),
    reason: z.string().min(1),
    note_url: z.string().optional(),
});
