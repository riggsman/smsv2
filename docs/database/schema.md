# Database Schema Document — Cameroon Bilingual School Management System (CBS)

**Source:** SRS v1.0 Section 5 (Database Design)  
**ORM:** Prisma (PostgreSQL 15+)  
**Version:** 1.0

---

## 1. Conventions

- Every core table has: `id` (UUID, PK), `school_id` (UUID, FK → schools), `created_at` (timestamptz), `updated_at` (timestamptz).
- No hard deletes for payments, grades, enrollments. Use `status` soft-delete + `deleted_at`.
- All `school_id` foreign keys use `ON DELETE RESTRICT` (history preserved).
- All monetary amounts stored as integer (XAF cents) — avoid float rounding.
- Indexes: `school_id` on every table; composite indexes on common query patterns (see per-table notes).
- Display names like `Form 1B` are built on the fly (`class_id + stream_id`), never stored.

---

## 2. Entity Relationship Summary

```
schools (1) ──< users (many)
schools (1) ──< teachers (many)
schools (1) ──< students (many)
schools (1) ──< parents (many)
schools (1) ──< classes (many)
schools (1) ──< streams (many)
schools (1) ──< classrooms (many)
schools (1) ──< subjects (many)
schools (1) ──< fee_structures (many)
schools (1) ──< promotion_rules (many)
schools (1) ──< remark_rules (many)
schools (1) ──< audit_logs (many)

users (1) ──< teachers (1:1 via user_id)
users (1) ──< students (1:1 via user_id)
users (1) ──< parents (1:1 via user_id)

classes (1) ──< enrollments (many)
classes (1) ──< stream_assignments (many)
classes (1) ──< teacher_assignments (many)
classes (1) ──< form_masters (many)
classes (1) ──< assessments (many)
classes (1) ──< student_attendance (many)
classes (1) ──< timetable (many)

streams (1) ──< enrollments (many)
streams (1) ──< stream_assignments (many)
streams (1) ──< teacher_assignments (many)
streams (1) ──< form_masters (many)
streams (1) ──< assessments (many)
streams (1) ──< student_attendance (many)
streams (1) ──< timetable (many)

subjects (1) ──< teacher_assignments (many)
subjects (1) ──< assessments (many)
subjects (1) ──< student_attendance (many)
subjects (1) ──< grades (many)
subjects (1) ──< timetable (many)

students (1) ──< enrollments (many)
students (1) ──< grades (many)
students (1) ──< student_attendance (many)
students (1) ──< invoices (many)

parents (1) ──< parent_links (many)
students (1) ──< parent_links (many)

academic_year (denormalized string on tables)

stream_assignments (1) ──< enrollments (many, via class+stream)
teacher_assignments (1) ──< assessments (many, via subject+class+stream)

assessments (1) ──< grades (many)

invoices (1) ──< payments (many)
payments (1) ──< receipts (1:1)
```

---

## 3. Table Definitions (Prisma Schema)

```prisma
generator client {
  provider = "prisma-client-js"
}

datasource db {
  provider = "postgresql"
  url      = env("DATABASE_URL")
}

// ============================================================
// IDENTITY & TENANCY
// ============================================================
model schools {
  id        String   @id @default(uuid()) @db.Uuid
  name      String
  section   String   // FR | EN | BILINGUAL
  city      String?
  logo      String?
  phone     String?
  status    String   @default("ACTIVE") // ACTIVE | SUSPENDED | CLOSED
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt

  users        users[]
  teachers     teachers[]
  students     students[]
  parents      parents[]
  classes      classes[]
  streams      streams[]
  classrooms   classrooms[]
  subjects     subjects[]
  feeStructures feeStructures[]
  promotionRules promotionRules[]
  remarkRules   remarkRules[]
  auditLogs     auditLogs[]

  @@index([school_id], name: "idx_schools_school_id") // placeholder; id is PK
  @@index([status])
}

model users {
  id            String   @id @default(uuid()) @db.Uuid
  schoolId      String   @db.Uuid
  role          String   // SUPER_ADMIN | SCHOOL_ADMIN | PRINCIPAL | BURSAR | TEACHER | STUDENT | PARENT
  name          String
  phone         String?
  email         String?  @unique
  passwordHash  String
  status        String   @default("ACTIVE") // ACTIVE | INACTIVE | DEACTIVATED
  language      String   @default("FR") // FR | EN
  createdAt     DateTime @default(now())
  updatedAt     DateTime @updatedAt

  school        schools @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  teacher       teachers?
  student       students?
  parent        parents?

  @@index([schoolId])
  @@index([role])
  @@index([email])
}

model teachers {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  userId      String   @unique @db.Uuid
  specialty   String?  // subject name
  status      String   @default("ACTIVE") // ACTIVE | INACTIVE
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school          schools @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  user            users   @relation(fields: [userId], references: [id], onDelete: Restrict)
  assignments     teacherAssignments[]
  formMasterOf    formMasters[]

  @@index([schoolId])
}

model students {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  userId      String   @unique @db.Uuid
  name        String
  dob         DateTime?
  gender      String?  // M | F | OTHER
  status      String   @default("ACTIVE") // ACTIVE | INACTIVE | TRANSFERRED | GRADUATED
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school          schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  user            users     @relation(fields: [userId], references: [id], onDelete: Restrict)
  enrollments     enrollments[]
  grades          grades[]
  attendance      studentAttendance[]
  invoices        invoices[]

  @@index([schoolId])
}

model parents {
  id        String   @id @default(uuid()) @db.Uuid
  schoolId  String   @db.Uuid
  userId    String   @unique @db.Uuid
  name      String
  phone     String
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt

  school      schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  user        users     @relation(fields: [userId], references: [id], onDelete: Restrict)
  links       parentLinks[]

  @@index([schoolId])
}

model parentLinks {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  parentId    String   @db.Uuid
  studentId   String   @db.Uuid
  relationship String  // FATHER | MOTHER | GUARDIAN | OTHER
  verified    Boolean  @default(false)
  createdAt   DateTime @default(now())

  school   schools  @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  parent   parents  @relation(fields: [parentId], references: [id], onDelete: Restrict)
  student  students @relation(fields: [studentId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([parentId])
  @@index([studentId])
  @@unique([parentId, studentId], name: "parent_links_parent_student_unique")
}

// ============================================================
// ACADEMIC STRUCTURE
// ============================================================
model classes {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  section     String   // FR | EN | BILINGUAL
  level       String   // PRIMARY | SECONDARY | UNIVERSITY
  name        String   // Form 1, 6e, Terminale, CM2, etc.
  cycle       String?  // 1st Cycle | 2nd Cycle | 1er Cycle | 2e Cycle
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school             schools        @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  streamAssignments  streamAssignments[]
  teacherAssignments teacherAssignments[]
  formMasters        formMasters[]
  enrollments        enrollments[]
  assessments        assessments[]
  studentAttendance  studentAttendance[]
  timetable          timetable[]
  feeStructures      feeStructures[]

  @@index([schoolId])
  @@unique([schoolId, name, level], name: "classes_school_name_level_unique")
}

model streams {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  name        String   // A, B, C (PURE — no teacher/classroom/class)
  capacity    Int      @default(45)
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school            schools        @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  streamAssignments streamAssignments[]
  teacherAssignments teacherAssignments[]
  formMasters       formMasters[]
  enrollments       enrollments[]
  assessments       assessments[]
  studentAttendance studentAttendance[]
  timetable         timetable[]

  @@index([schoolId])
  @@unique([schoolId, name], name: "streams_school_name_unique")
}

model classrooms {
  id        String   @id @default(uuid()) @db.Uuid
  schoolId  String   @db.Uuid
  name      String   // Room 4
  capacity  Int
  block     String?
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt

  school          schools      @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  streamAssignments streamAssignments[]
  timetable       timetable[]

  @@index([schoolId])
}

model subjects {
  id        String   @id @default(uuid()) @db.Uuid
  schoolId  String   @db.Uuid
  name      String   // Maths, English
  code      String?
  cycle     String?  // PRIMARY | SECONDARY | UNIVERSITY
  createdAt DateTime @default(now())
  updatedAt DateTime @updatedAt

  school          schools      @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  teacherAssignments teacherAssignments[]
  assessments     assessments[]
  grades          grades[]
  studentAttendance studentAttendance[]
  timetable       timetable[]

  @@index([schoolId])
  @@unique([schoolId, code], name: "subjects_school_code_unique")
}

model streamAssignments {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String   // 2026-2027
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  classroomId  String   @db.Uuid
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools      @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  class    classes      @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams      @relation(fields: [streamId], references: [id], onDelete: Restrict)
  classroom classrooms   @relation(fields: [classroomId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear])
  @@unique([schoolId, academicYear, classId, streamId], name: "stream_assignments_unique")
}

// ============================================================
// TEACHERS
// ============================================================
model teacherAssignments {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  teacherId    String   @db.Uuid
  subjectId    String   @db.Uuid
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools    @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  teacher  teachers   @relation(fields: [teacherId], references: [id], onDelete: Restrict)
  subject  subjects   @relation(fields: [subjectId], references: [id], onDelete: Restrict)
  class    classes    @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams    @relation(fields: [streamId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear])
  @@index([teacherId])
  @@unique([schoolId, academicYear, teacherId, subjectId, classId, streamId], name: "teacher_assignments_unique")
}

model formMasters {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  teacherId    String   @db.Uuid
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  class    classes  @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams  @relation(fields: [streamId], references: [id], onDelete: Restrict)
  teacher  teachers @relation(fields: [teacherId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear])
  @@unique([schoolId, academicYear, classId, streamId], name: "form_masters_unique")
}

// ============================================================
// ADMISSION & ENROLLMENT
// ============================================================
model enrollments {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  studentId    String   @db.Uuid
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  cycle        String?
  track        String?  // GENERAL | ARTS | SCIENCES
  series       String?  // A1..A4, C, D, S1..S3
  status       String   @default("ACTIVE") // ACTIVE | TRANSFERRED | PROMOTED | REPEAT | GRADUATED | BLOCKED
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools  @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student  students @relation(fields: [studentId], references: [id], onDelete: Restrict)
  class    classes  @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams  @relation(fields: [streamId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear])
  @@index([studentId])
  @@unique([schoolId, studentId, academicYear], name: "enrollments_student_year_unique")
}

// ============================================================
// ACADEMICS
// ============================================================
model assessments {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  subjectId    String   @db.Uuid
  term         Int      // 1 | 2 | 3
  sequence     Int?     // 1-6 (Primary/Secondary); null for University CA
  type         String   // SEQUENCE | EXAM | CA
  date         DateTime
  maxMark      Float    // /20 or /100
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  class    classes  @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams  @relation(fields: [streamId], references: [id], onDelete: Restrict)
  subject  subjects @relation(fields: [subjectId], references: [id], onDelete: Restrict)
  grades   grades[]

  @@index([schoolId])
  @@index([academicYear])
  @@index([classId, streamId, subjectId, term])
}

model grades {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  studentId   String   @db.Uuid
  assessmentId String  @db.Uuid
  subjectId   String   @db.Uuid
  mark        Float    // 0 <= mark <= max_mark
  maxMark     Float
  teacherId   String   @db.Uuid
  enteredAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school     schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student    students  @relation(fields: [studentId], references: [id], onDelete: Restrict)
  assessment assessments @relation(fields: [assessmentId], references: [id], onDelete: Restrict)
  subject    subjects  @relation(fields: [subjectId], references: [id], onDelete: Restrict)
  teacher    teachers  @relation(fields: [teacherId], references: [id], onDelete: Restrict)
  history    gradeHistory[]

  @@index([schoolId])
  @@index([studentId])
  @@index([assessmentId])
  @@unique([studentId, assessmentId], name: "grades_student_assessment_unique")
  @@check("mark_range", "mark >= 0 AND mark <= max_mark")
}

model gradeHistory {
  id        String   @id @default(uuid()) @db.Uuid
  gradeId   String   @db.Uuid
  oldMark   Float?
  newMark   Float?
  changedBy String   @db.Uuid
  reason    String?
  at        DateTime @default(now())

  grade grades @relation(fields: [gradeId], references: [id], onDelete: Cascade)

  @@index([gradeId])
}

model remarkRules {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  level       String   // PRIMARY | SECONDARY | UNIVERSITY
  system      String   // /20 | /100 | GPA
  minMark     Float
  maxMark     Float
  grade       String   // Excellent | A | etc.
  mentionFr   String?
  mentionEn   String?
  remarkFr    String?
  remarkEn    String?
  active      Boolean  @default(true)
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school schools @relation(fields: [schoolId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([level, system, active])
}

model reportCards {
  id             String   @id @default(uuid()) @db.Uuid
  schoolId       String   @db.Uuid
  studentId      String   @db.Uuid
  academicYear   String
  term           Int
  average        Float?
  rank           Int?
  totalStudents  Int?
  mention        String?
    overallRemark String?
  pdfUrl         String?
  status         String   @default("DRAFT") // DRAFT | PUBLISHED | DOWNLOADED
  createdAt      DateTime @default(now())
  updatedAt      DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student  students  @relation(fields: [studentId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([studentId, academicYear, term])
}

// ============================================================
// ATTENDANCE & TIMETABLE
// ============================================================
model studentAttendance {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  academicYear String
  studentId   String   @db.Uuid
  classId     String   @db.Uuid
  streamId    String   @db.Uuid
  subjectId   String   @db.Uuid
  teacherId   String   @db.Uuid
  date        DateTime
  status      String   // PRESENT | ABSENT | LATE | EXCUSED
  reason      String?
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student  students  @relation(fields: [studentId], references: [id], onDelete: Restrict)
  class    classes  @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams  @relation(fields: [streamId], references: [id], onDelete: Restrict)
  subject  subjects @relation(fields: [subjectId], references: [id], onDelete: Restrict)
  teacher  teachers @relation(fields: [teacherId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([studentId, date])
  @@index([classId, streamId, date])
}

model teacherAttendance {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  date         DateTime
  teacherId    String   @db.Uuid
  status       String   // PRESENT | ABSENT | LATE | ON_LEAVE
  checkIn      DateTime?
  checkOut     DateTime?
  taughtPeriods Int    @default(0)
  missedPeriods Int    @default(0)
  reason       String?
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  teacher  teachers  @relation(fields: [teacherId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([teacherId, date])
}

model timetable {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  day          Int      // 1=Mon .. 5=Fri
  period       Int      // 1..N
  start        DateTime
  end          DateTime
  classId      String   @db.Uuid
  streamId     String   @db.Uuid
  subjectId    String   @db.Uuid
  teacherId    String   @db.Uuid
  classroomId  String   @db.Uuid
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools    @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  class    classes   @relation(fields: [classId], references: [id], onDelete: Restrict)
  stream   streams   @relation(fields: [streamId], references: [id], onDelete: Restrict)
  subject  subjects  @relation(fields: [subjectId], references: [id], onDelete: Restrict)
  teacher  teachers  @relation(fields: [teacherId], references: [id], onDelete: Restrict)
  classroom classrooms @relation(fields: [classroomId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear])
  @@index([day, period])
  @@unique([schoolId, academicYear, day, period, classId, streamId], name: "timetable_class_stream_slot_unique")
  @@unique([schoolId, academicYear, day, period, teacherId], name: "timetable_teacher_slot_unique")
  @@unique([schoolId, academicYear, day, period, classroomId], name: "timetable_classroom_slot_unique")
}

// ============================================================
// FEES & PAYMENTS
// ============================================================
model feeStructures {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  academicYear String
  classId      String   @db.Uuid
  feeType      String   // TUITION | REGISTRATION | UNIFORM | PTA | OTHER
  amount       Int      // XAF cents
  description  String?
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school  schools  @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  class   classes @relation(fields: [classId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear, classId])
}

model invoices {
  id           String   @id @default(uuid()) @db.Uuid
  schoolId     String   @db.Uuid
  studentId    String   @db.Uuid
  academicYear String
  totalAmount  Int      // XAF cents
  paidAmount   Int      @default(0)
  balance      Int      @default(0)
  status       String   @default("UNPAID") // UNPAID | PARTIAL | PAID | OVERPAID
  createdAt    DateTime @default(now())
  updatedAt    DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student  students  @relation(fields: [studentId], references: [id], onDelete: Restrict)
  payments payments[]

  @@index([schoolId])
  @@index([studentId])
  @@index([status])
}

model payments {
  id               String   @id @default(uuid()) @db.Uuid
  schoolId         String   @db.Uuid
  invoiceId        String   @db.Uuid
  studentId        String   @db.Uuid
  amount           Int      // XAF cents
  method           String   // CASH | BANK | MOMO
  status           String   @default("PENDING") // PENDING | CONFIRMED | FAILED | MISMATCH | REVERSED
  momoTransactionId String?  @unique
  receiptNumber    String?
  receiptPdfUrl    String?
  createdBy        String   @db.Uuid // user_id of bursar/system
  confirmedAt      DateTime?
  createdAt        DateTime @default(now())
  updatedAt        DateTime @updatedAt

  school   schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  invoice  invoices  @relation(fields: [invoiceId], references: [id], onDelete: Restrict)
  student  students  @relation(fields: [studentId], references: [id], onDelete: Restrict)
  receipts receipts?

  @@index([schoolId])
  @@index([invoiceId])
  @@index([studentId])
  @@index([method, status])
  @@index([momoTransactionId])
}

model receipts {
  id             String   @id @default(uuid()) @db.Uuid
  schoolId       String   @db.Uuid
  paymentId      String   @unique @db.Uuid
  receiptNumber  String   @unique // REC-YYYY-XXXXX
  pdfUrl         String?
  downloadedAt   DateTime?
  downloadedBy   String?  @db.Uuid
  createdAt      DateTime @default(now())
  updatedAt      DateTime @updatedAt

  school   schools  @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  payment  payments @relation(fields: [paymentId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([receiptNumber])
}

// ============================================================
// PROMOTION
// ============================================================
model promotionRules {
  id                 String   @id @default(uuid()) @db.Uuid
  schoolId           String   @db.Uuid
  academicYear       String
  level              String   // PRIMARY | SECONDARY | UNIVERSITY
  classFrom          String
  minAverage         Float    // 0..20
  maxFailedSubjects  Int
  minAttendance      Float    // percent
  feesMustBePaid     Boolean  @default(false)
  examRequired       String?  // CEP | BEPC | Probatoire | Bac | GCE O-Level | GCE A-Level | None
  repeatLimit        Int      @default(2)
  createdAt          DateTime @default(now())
  updatedAt          DateTime @updatedAt

  school schools @relation(fields: [schoolId], references: [id], onDelete: Restrict)

  @@index([schoolId])
  @@index([academicYear, level])
}

model promotionResults {
  id          String   @id @default(uuid()) @db.Uuid
  schoolId    String   @db.Uuid
  studentId   String   @db.Uuid
  yearFrom    String
  yearTo      String
  classFrom   String
  classTo     String?
  average     Float?
  decision    String   // PROMOTED | REPEAT | COUNCIL | BLOCKED | GRADUATED
  reason      String?
  approvedBy  String?  @db.Uuid
  approvedAt  DateTime?
  createdAt   DateTime @default(now())
  updatedAt   DateTime @updatedAt

  school    schools   @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  student   students  @relation(fields: [studentId], references: [id], onDelete: Restrict)
  approver  users?    @relation(fields: [approvedBy], references: [id], onDelete: SetNull)

  @@index([schoolId])
  @@index([studentId, yearFrom])
  @@index([decision])
}

// ============================================================
// AUDIT
// ============================================================
model auditLogs {
  id        String   @id @default(uuid()) @db.Uuid
  schoolId  String   @db.Uuid
  userId    String?  @db.Uuid
  action    String   // CREATE | UPDATE | DELETE | LOGIN | LOGOUT | PAYMENT | PROMOTION | GRADE_CHANGE
  entity    String   // table name
  entityId  String?
  oldValue  Json?
  newValue  Json?
  ip        String?
  at        DateTime @default(now())

  school schools @relation(fields: [schoolId], references: [id], onDelete: Restrict)
  user   users?   @relation(fields: [userId], references: [id], onDelete: SetNull)

  @@index([schoolId])
  @@index([userId])
  @@index([entity, entityId])
  @@index([at])
}
```

---

## 4. Migration Order (Dependency-First)

| Order | Migration | Tables Created | Depends On |
|-------|-----------|----------------|------------|
| 001 | `001-identity-tenancy` | schools, users | — |
| 002 | `002-teachers-students-parents` | teachers, students, parents, parent_links | 001 |
| 003 | `003-academic-structure` | classes, streams, classrooms, subjects | 001 |
| 004 | `004-stream-assignments` | stream_assignments | 001, 003 |
| 005 | `005-teacher-management` | teacher_assignments, form_masters | 001, 003, 002 |
| 006 | `006-enrollment` | enrollments | 001, 002, 003 |
| 007 | `007-fees-structures-invoices` | fee_structures, invoices | 001, 002, 003, 006 |
| 008 | `008-payments-receipts` | payments, receipts | 007 |
| 009 | `009-academics` | assessments, grades, grade_history, remark_rules, report_cards | 001, 002, 003, 006 |
| 010 | `010-attendance-timetable` | student_attendance, teacher_attendance, timetable | 001, 002, 003, 006 |
| 011 | `011-promotion` | promotion_rules, promotion_results | 001, 002, 003, 006, 009 |
| 012 | `012-audit` | audit_logs | 001 |

**Frontend follows the same order:** screens for a module are built only after its backend endpoints + migrations are stable (or mocked).

---

## 5. Key Constraints & Indexes

| Constraint | Location | Purpose |
|------------|----------|---------|
| `enrollments(student_id, academic_year)` unique | 006 | One enrollment per student per year (SRS FR-4.7) |
| `teacher_assignments(teacher_id, subject_id, class_id, stream_id, academic_year)` unique | 005 | Prevent duplicate teacher assignments (SRS FR-3.2) |
| `stream_assignments(school_id, academic_year, class_id, stream_id)` unique | 004 | Prevent duplicate stream assignment per year (SRS FR-2.6) |
| `payments(momo_transaction_id)` unique (where not null) | 008 | Idempotent MoMo callbacks (SRS FR-8.9) |
| `grades.mark BETWEEN 0 AND max_mark` | 009 | Grade validation (SRS FR-5.4) |
| `timetable` triple uniqueness (class/stream slot, teacher slot, classroom slot) | 010 | Conflict-free timetable (SRS FR-7.3) |
| All FKs `ON DELETE RESTRICT` | all | No cascade delete; history preserved (SRS 2.4) |
| `audit_logs` append-only (no UPDATE trigger) | 012 | Immutable audit trail (SRS Section 8) |

---

## 6. Seed Data (Default Configuration)

| Table | Seed | Notes |
|-------|------|-------|
| `remark_rules` | /20 ranges (18-20 → 0-7.99), /100 ranges, GPA ranges | SRS Section 9.1; editable by Admin, applies to next term |
| `promotion_rules` | Default mapping (CM2→6e CEP, 3e→2nde BEPC, etc.) | SRS Section 9.2 |
| `users` | Super Admin (platform) | Created via CLI seed; first school admin self-registers |

---

**End of Database Schema Document.**