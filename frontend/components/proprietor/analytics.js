export const PASS_PERCENT = 50;
// Defaults. The school's own limits (GET /institution/health/thresholds) are copied in by
// applyHealthThresholds when the owner workspace loads, so every page uses the same values.
export const HEALTH = {
    passGood: 70,
    passWatch: 50,
    collectionGood: 80,
    collectionWatch: 60,
    capacityAlert: 90,
    subjectAlert: 60,
    subjectSample: 5,
    studentsPerTeacherGood: 40,
    studentsPerTeacherWatch: 60,
    spendIncreaseAlert: 25,
};
export function applyHealthThresholds(values) {
    if (values && typeof values === "object")
        Object.assign(HEALTH, values);
}
const PENDING = new Set(["SUBMITTED", "PENDING", "AWAITING", "AWAITING_APPROVAL", "REVIEW"]);
const REJECTED = new Set(["REJECTED", "DECLINED"]);
const ADMIN_ROLES = new Set(["SCHOOL_ADMIN", "PRINCIPAL", "BURSAR", "INSTITUTION_ADMIN"]);
export function formatCount(value) {
    return new Intl.NumberFormat("fr-FR").format(value);
}
export function formatMoney(value, compact = false) {
    if (!Number.isFinite(value))
        return "—";
    if (compact && Math.abs(value) >= 1_000_000)
        return `${(value / 1_000_000).toFixed(1)}M`;
    return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(Math.round(value));
}
export function formatPercent(value, digits = 0) {
    if (value == null || Number.isNaN(value))
        return "—";
    return `${value.toFixed(digits)}%`;
}
export function formatDate(value) {
    if (!value)
        return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime()))
        return "—";
    return date.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
}
export function formatRole(role) {
    return role
        .split("_")
        .map((part) => part.charAt(0) + part.slice(1).toLowerCase())
        .join(" ");
}
export function termLabel(term, semesters = false) {
    if (semesters)
        return ["", "First semester", "Second semester"][term] || `Semester ${term}`;
    return ["", "First term", "Second term", "Third term"][term] || `Term ${term}`;
}
export function listYears(data) {
    const years = new Set();
    for (const student of data.students)
        if (student.academic_year)
            years.add(student.academic_year);
    for (const invoice of data.invoices)
        if (invoice.academic_year)
            years.add(invoice.academic_year);
    for (const assessment of data.assessments)
        if (assessment.academic_year)
            years.add(assessment.academic_year);
    for (const purchase of data.inventory?.purchases || [])
        if (purchase.academic_year)
            years.add(purchase.academic_year);
    for (const expense of data.inventory?.expenses || [])
        if (expense.academic_year)
            years.add(expense.academic_year);
    return [...years].sort((a, b) => b.localeCompare(a));
}
export function previousYear(years, year) {
    const index = years.indexOf(year);
    if (index < 0)
        return null;
    return years[index + 1] ?? null;
}
function yearStart(year) {
    if (!year)
        return null;
    const match = year.match(/\d{4}/);
    if (!match)
        return null;
    return new Date(Date.UTC(Number(match[0]), 8, 1));
}
function inYear(recordYear, year) {
    return year === "all" || recordYear === year;
}
function appStatus(student) {
    return (student.application_status || "").toUpperCase();
}
export function isPending(student) {
    return PENDING.has(appStatus(student));
}
export function isRejected(student) {
    return REJECTED.has(appStatus(student));
}
export function isEnrolled(student) {
    return student.status === "ACTIVE" && !isPending(student) && !isRejected(student);
}
function isNew(student) {
    const start = yearStart(student.academic_year);
    if (!start)
        return false;
    const created = new Date(student.created_at);
    return !Number.isNaN(created.getTime()) && created >= start;
}
export function genderOf(value) {
    const gender = (value || "").toUpperCase();
    if (gender === "M" || gender === "MALE")
        return "male";
    if (gender === "F" || gender === "FEMALE")
        return "female";
    return "other";
}
function mean(values) {
    if (!values.length)
        return null;
    return values.reduce((sum, value) => sum + value, 0) / values.length;
}
function rate(part, whole) {
    if (!whole)
        return null;
    return (part / whole) * 100;
}
export function toneForStatus(status) {
    const value = status.toUpperCase();
    if (["ACTIVE", "PAID", "CONFIRMED", "APPROVED", "GOOD", "FULLY PAID"].includes(value))
        return "good";
    if (["PARTIAL", "PENDING", "SUBMITTED", "INACTIVE", "TRANSFERRED", "MONITOR"].includes(value))
        return "watch";
    if (["UNPAID", "REJECTED", "FAILED", "SUSPENDED", "OUTSTANDING"].includes(value))
        return "bad";
    return "info";
}
function populationForYear(data, year) {
    const rows = data.students.filter((student) => inYear(student.academic_year, year));
    const enrolled = rows.filter(isEnrolled);
    let male = 0;
    let female = 0;
    let other = 0;
    for (const student of enrolled) {
        const gender = genderOf(student.gender);
        if (gender === "male")
            male += 1;
        else if (gender === "female")
            female += 1;
        else
            other += 1;
    }
    const newcomers = enrolled.filter(isNew).length;
    return {
        enrolled: enrolled.length,
        male,
        female,
        other,
        inactive: rows.filter((student) => student.status === "INACTIVE").length,
        transferred: rows.filter((student) => student.status === "TRANSFERRED").length,
        graduated: rows.filter((student) => student.status === "GRADUATED").length,
        suspended: rows.filter((student) => student.status === "SUSPENDED").length,
        pending: rows.filter(isPending).length,
        newcomers,
        returning: enrolled.filter((student) => !isNew(student)).length,
        classCount: new Set(enrolled.map((student) => student.class_name || "Unassigned")).size,
        priorEnrolled: null,
        priorNewcomers: null,
    };
}
export function buildPopulation(data, filters, years) {
    const current = populationForYear(data, filters.year);
    const prior = previousYear(years, filters.year);
    if (!prior)
        return current;
    const previous = populationForYear(data, prior);
    return { ...current, priorEnrolled: previous.enrolled, priorNewcomers: previous.newcomers };
}
export function changeText(current, previous) {
    if (previous == null || previous === 0)
        return null;
    const delta = ((current - previous) / previous) * 100;
    const positive = delta >= 0;
    return { text: `${positive ? "↑" : "↓"} ${Math.abs(delta).toFixed(1)}% vs prior year`, positive };
}
export function buildStaff(data, filters) {
    const className = new Map(data.classes.map((item) => [item.id, item.name]));
    const subjectName = new Map(data.subjects.map((item) => [item.id, item.name]));
    const streamName = new Map(data.streams.map((item) => [item.id, item.name]));
    const byUser = new Map();
    for (const member of data.memberships) {
        if (member.user_role === "STUDENT" || member.user_role === "PARENT" || member.user_role === "PROPRIETOR")
            continue;
        byUser.set(member.user_id, {
            key: `user-${member.user_id}`,
            name: member.user_name,
            staffId: `USR-${member.user_id}`,
            role: member.user_role,
            category: ADMIN_ROLES.has(member.user_role) ? "Administrative" : "Support",
            status: member.status,
            email: member.user_email,
            phone: member.user_phone,
            specialty: null,
            since: member.created_at,
            classes: "—",
            subjects: "—",
            formMaster: "—",
            teacherId: null,
        });
    }
    for (const teacher of data.teachers) {
        const existing = byUser.get(teacher.user_id);
        const row = existing ?? {
            key: `teacher-${teacher.id}`,
            name: teacher.name || `Teacher #${teacher.id}`,
            staffId: `TCH-${teacher.id}`,
            role: "TEACHER",
            category: "Teaching",
            status: teacher.status,
            email: teacher.email ?? null,
            phone: teacher.phone ?? null,
            specialty: teacher.specialty,
            since: teacher.created_at,
            classes: "—",
            subjects: "—",
            formMaster: "—",
            teacherId: teacher.id,
        };
        row.teacherId = teacher.id;
        row.specialty = teacher.specialty;
        row.category = "Teaching";
        row.status = teacher.status || row.status;
        if (teacher.name)
            row.name = teacher.name;
        if (teacher.email)
            row.email = teacher.email;
        if (teacher.phone)
            row.phone = teacher.phone;
        row.staffId = `TCH-${teacher.id}`;
        byUser.set(teacher.user_id, row);
    }
    const rows = [...byUser.values()];
    const assignments = data.assignments.filter((item) => inYear(item.academic_year, filters.year));
    const masters = data.formMasters.filter((item) => inYear(item.academic_year, filters.year));
    for (const row of rows) {
        if (row.teacherId == null)
            continue;
        const mine = assignments.filter((item) => item.teacher_id === row.teacherId);
        const classes = [...new Set(mine.map((item) => className.get(item.class_id) || `Class ${item.class_id}`))];
        const subjects = [...new Set(mine.map((item) => subjectName.get(item.subject_id) || `Subject ${item.subject_id}`))];
        row.classes = classes.length ? classes.join(", ") : "—";
        row.subjects = subjects.length ? subjects.join(", ") : "—";
        const master = masters.find((item) => item.teacher_id === row.teacherId);
        row.formMaster = master
            ? `${className.get(master.class_id) || "Class"} · ${streamName.get(master.stream_id) || "Stream"}`
            : "—";
    }
    const visible = rows.sort((a, b) => a.name.localeCompare(b.name));
    return {
        total: visible.length,
        teaching: visible.filter((row) => row.category === "Teaching").length,
        administrative: visible.filter((row) => row.category === "Administrative").length,
        support: visible.filter((row) => row.category === "Support").length,
        active: visible.filter((row) => row.status === "ACTIVE").length,
        inactive: visible.filter((row) => row.status !== "ACTIVE").length,
        rows: visible,
    };
}
export function buildClasses(data, filters) {
    const enrolled = data.students.filter((student) => inYear(student.academic_year, filters.year) && isEnrolled(student));
    const buckets = new Map();
    for (const student of enrolled) {
        const className = student.class_name || "Unassigned";
        const bucket = buckets.get(className) ?? {
            className,
            male: 0,
            female: 0,
            other: 0,
            total: 0,
            streams: 0,
            capacity: null,
            utilization: null,
            streamNames: new Set(),
        };
        const gender = genderOf(student.gender);
        if (gender === "male")
            bucket.male += 1;
        else if (gender === "female")
            bucket.female += 1;
        else
            bucket.other += 1;
        bucket.total += 1;
        if (student.stream_name)
            bucket.streamNames.add(student.stream_name);
        buckets.set(className, bucket);
    }
    const classByName = new Map(data.classes.map((item) => [item.name, item]));
    const capacityByStream = new Map(data.streams.map((item) => [item.id, item.capacity]));
    const rows = [...buckets.values()]
        .map((bucket) => {
        const cls = classByName.get(bucket.className);
        const assigned = cls
            ? data.streamAssignments.filter((item) => item.class_id === cls.id && inYear(item.academic_year, filters.year))
            : [];
        const streamIds = new Set(assigned.map((item) => item.stream_id));
        const capacity = streamIds.size
            ? [...streamIds].reduce((sum, id) => sum + (capacityByStream.get(id) || 0), 0)
            : null;
        return {
            className: bucket.className,
            male: bucket.male,
            female: bucket.female,
            other: bucket.other,
            total: bucket.total,
            streams: Math.max(bucket.streamNames.size, streamIds.size),
            capacity,
            utilization: capacity ? (bucket.total / capacity) * 100 : null,
        };
    })
        .sort((a, b) => b.total - a.total || a.className.localeCompare(b.className));
    const ranked = rows.filter((row) => row.total > 0);
    return {
        rows,
        highest: ranked[0]?.className ?? null,
        lowest: ranked.length > 1 ? ranked[ranked.length - 1].className : null,
    };
}
function collectScores(data, year, term, classId, subjectId) {
    const assessments = new Map(data.assessments.map((item) => [item.id, item]));
    const scores = [];
    for (const grade of data.grades) {
        if (grade.approval_status && grade.approval_status !== "APPROVED")
            continue;
        if (!grade.max_mark)
            continue;
        const assessment = assessments.get(grade.assessment_id);
        if (!assessment)
            continue;
        if (!inYear(assessment.academic_year, year))
            continue;
        if (term !== "all" && String(assessment.term) !== term)
            continue;
        if (classId !== "all" && String(assessment.class_id) !== classId)
            continue;
        if (subjectId !== "all" && String(grade.subject_id) !== subjectId)
            continue;
        scores.push({
            studentId: grade.student_id,
            subjectId: grade.subject_id,
            classId: assessment.class_id,
            term: assessment.term,
            year: assessment.academic_year,
            percent: (grade.mark / grade.max_mark) * 100,
        });
    }
    return scores;
}
function summariseStudents(scores) {
    const grouped = new Map();
    for (const score of scores) {
        const list = grouped.get(score.studentId) ?? [];
        list.push(score.percent);
        grouped.set(score.studentId, list);
    }
    const averages = [...grouped.values()].map((list) => mean(list) ?? 0);
    const passed = averages.filter((value) => value >= PASS_PERCENT).length;
    return {
        students: averages.length,
        passed,
        failed: averages.length - passed,
        passRate: rate(passed, averages.length),
        failRate: averages.length ? ((averages.length - passed) / averages.length) * 100 : null,
        average: mean(scores.map((score) => score.percent)),
        highest: averages.length ? Math.max(...averages) : null,
        lowest: averages.length ? Math.min(...averages) : null,
    };
}
export function buildAcademics(data, filters, years, options) {
    const classId = options?.classId ?? "all";
    const subjectId = options?.subjectId ?? "all";
    const semesters = options?.usesSemesters === true;
    const classNames = new Map(data.classes.map((item) => [item.id, item.name]));
    const subjectNames = new Map(data.subjects.map((item) => [item.id, item.name]));
    const scores = collectScores(data, filters.year, filters.term, classId, subjectId);
    const overall = summariseStudents(scores);
    const byClassMap = new Map();
    const bySubjectMap = new Map();
    const byTermMap = new Map();
    for (const score of scores) {
        byClassMap.set(score.classId, [...(byClassMap.get(score.classId) ?? []), score]);
        bySubjectMap.set(score.subjectId, [...(bySubjectMap.get(score.subjectId) ?? []), score]);
        byTermMap.set(score.term, [...(byTermMap.get(score.term) ?? []), score]);
    }
    const byClass = [...byClassMap.entries()]
        .map(([id, rows]) => ({
        className: classNames.get(id) || `Class ${id}`,
        ...summariseStudents(rows),
    }))
        .sort((a, b) => (b.average ?? -1) - (a.average ?? -1));
    const bySubject = [...bySubjectMap.entries()]
        .map(([id, rows]) => {
        const passed = rows.filter((row) => row.percent >= PASS_PERCENT).length;
        return {
            subject: subjectNames.get(id) || `Subject ${id}`,
            average: mean(rows.map((row) => row.percent)),
            passRate: rate(passed, rows.length),
            failRate: rows.length ? ((rows.length - passed) / rows.length) * 100 : null,
            scores: rows.length,
        };
    })
        .sort((a, b) => (b.average ?? -1) - (a.average ?? -1));
    const byTerm = (semesters ? [1, 2] : [1, 2, 3]).map((term) => ({
        term,
        label: termLabel(term, semesters),
        average: mean((byTermMap.get(term) ?? []).map((row) => row.percent)),
    }));
    const byYear = years.map((year) => {
        const yearScores = collectScores(data, year, "all", "all", subjectId);
        const summary = summariseStudents(yearScores);
        return { year, average: summary.average, passRate: summary.passRate };
    });
    const prior = previousYear(years, filters.year);
    const declining = [];
    if (prior) {
        const currentSubjects = collectScores(data, filters.year, "all", classId, "all");
        const previousSubjects = collectScores(data, prior, "all", classId, "all");
        const currentMap = new Map();
        const previousMap = new Map();
        for (const score of currentSubjects)
            currentMap.set(score.subjectId, [...(currentMap.get(score.subjectId) ?? []), score]);
        for (const score of previousSubjects)
            previousMap.set(score.subjectId, [...(previousMap.get(score.subjectId) ?? []), score]);
        for (const [id, rows] of currentMap) {
            const before = previousMap.get(id) ?? [];
            if (rows.length < HEALTH.subjectSample || before.length < HEALTH.subjectSample)
                continue;
            const currentRate = rate(rows.filter((row) => row.percent >= PASS_PERCENT).length, rows.length) ?? 0;
            const previousRate = rate(before.filter((row) => row.percent >= PASS_PERCENT).length, before.length) ?? 0;
            if (currentRate < previousRate) {
                declining.push({
                    subject: subjectNames.get(id) || `Subject ${id}`,
                    current: currentRate,
                    previous: previousRate,
                });
            }
        }
        declining.sort((a, b) => b.previous - b.current - (a.previous - a.current));
    }
    const bestClass = byClass.find((row) => row.average != null)?.className ?? null;
    const bestSubject = bySubject.find((row) => row.average != null)?.subject ?? null;
    return { ...overall, byClass, bySubject, byTerm, byYear, declining: declining.slice(0, 5), bestClass, bestSubject, scored: scores.length };
}
export function buildAdmissions(data, filters) {
    const rows = data.students.filter((student) => inYear(student.academic_year, filters.year));
    const newcomers = rows.filter((student) => isEnrolled(student) && isNew(student));
    const byYearMap = new Map();
    for (const student of data.students) {
        if (!student.academic_year || isRejected(student))
            continue;
        byYearMap.set(student.academic_year, (byYearMap.get(student.academic_year) || 0) + 1);
    }
    const ordered = [...byYearMap.entries()].sort((a, b) => a[0].localeCompare(b[0]));
    const byYear = ordered.map(([year, count], index) => ({
        year,
        count,
        change: index === 0 ? null : count - ordered[index - 1][1],
    }));
    const classMap = new Map();
    for (const student of newcomers) {
        const name = student.class_name || "Unassigned";
        classMap.set(name, (classMap.get(name) || 0) + 1);
    }
    // Applications that are not students yet (converted ones are counted as students above).
    const applications = (data.applications || []).filter((app) => inYear(app.academic_year, filters.year));
    const openApps = applications.filter((app) => ["SUBMITTED", "UNDER_REVIEW", "AWAITING_DOCUMENTS", "AWAITING_PAYMENT"].includes(app.status)).length;
    return {
        newcomers: newcomers.length,
        returning: rows.filter((student) => isEnrolled(student) && !isNew(student)).length,
        pending: rows.filter(isPending).length + openApps,
        approved: rows.filter((student) => isEnrolled(student) || ["ACTIVE", "APPROVED", "ADMITTED"].includes(appStatus(student))).length
            + applications.filter((app) => app.status === "APPROVED").length,
        rejected: rows.filter(isRejected).length + applications.filter((app) => app.status === "REJECTED").length,
        applications: applications.length,
        withdrawn: rows.filter((student) => student.status === "TRANSFERRED" || student.status === "INACTIVE").length,
        maleNew: newcomers.filter((student) => genderOf(student.gender) === "male").length,
        femaleNew: newcomers.filter((student) => genderOf(student.gender) === "female").length,
        byYear,
        byClass: [...classMap.entries()]
            .map(([className, count]) => ({ className, count }))
            .sort((a, b) => b.count - a.count),
        recent: [...rows].sort((a, b) => b.created_at.localeCompare(a.created_at)).slice(0, 12),
    };
}
export function buildFinance(data, filters) {
    const invoices = data.invoices.filter((invoice) => inYear(invoice.academic_year, filters.year));
    const students = new Map(data.students.map((student) => [student.id, student]));
    const expected = invoices.reduce((sum, invoice) => sum + (invoice.total_amount || 0), 0);
    const collected = invoices.reduce((sum, invoice) => sum + (invoice.paid_amount || 0), 0);
    // Approved discounts, scholarships, waivers and exemptions (net of fines); expected fees
    // above already exclude them because invoice totals are adjusted on the server.
    const adjustments = invoices.reduce((sum, invoice) => sum + (invoice.adjustment_amount || 0), 0);
    const outstanding = invoices.reduce((sum, invoice) => sum + (invoice.balance || 0), 0);
    const byStudent = new Map();
    for (const invoice of invoices) {
        if (invoice.student_id == null)
            continue;
        const current = byStudent.get(invoice.student_id) ?? { expected: 0, collected: 0, outstanding: 0 };
        current.expected += invoice.total_amount || 0;
        current.collected += invoice.paid_amount || 0;
        current.outstanding += invoice.balance || 0;
        byStudent.set(invoice.student_id, current);
    }
    let fullyPaid = 0;
    let partial = 0;
    let withBalance = 0;
    const people = [...byStudent.entries()].map(([id, totals]) => {
        const student = students.get(id);
        let status = "Outstanding";
        if (totals.expected > 0 && totals.outstanding <= 0) {
            status = "Fully paid";
            fullyPaid += 1;
        }
        else if (totals.collected > 0 && totals.outstanding > 0) {
            status = "Partial";
            partial += 1;
            withBalance += 1;
        }
        else if (totals.outstanding > 0) {
            withBalance += 1;
        }
        return {
            id,
            name: student?.name || `Student ${id}`,
            className: student?.class_name || "—",
            ...totals,
            status,
        };
    });
    const classTotals = new Map();
    for (const person of people) {
        const bucket = classTotals.get(person.className) ?? { expected: 0, collected: 0, outstanding: 0 };
        bucket.expected += person.expected;
        bucket.collected += person.collected;
        bucket.outstanding += person.outstanding;
        classTotals.set(person.className, bucket);
    }
    const invoiceIds = new Set(invoices.map((invoice) => invoice.id));
    const confirmed = data.payments.filter((payment) => payment.status === "CONFIRMED" && (filters.year === "all" || invoiceIds.has(payment.invoice_id)));
    const methodMap = new Map();
    const monthMap = new Map();
    const now = new Date();
    const weekStart = now.getTime() - 7 * 24 * 60 * 60 * 1000;
    let today = 0;
    let week = 0;
    for (const payment of confirmed) {
        const method = methodMap.get(payment.method) ?? { amount: 0, count: 0 };
        method.amount += payment.amount || 0;
        method.count += 1;
        methodMap.set(payment.method, method);
        const raw = payment.received_at || payment.created_at;
        const date = new Date(raw);
        if (Number.isNaN(date.getTime()))
            continue;
        const month = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
        monthMap.set(month, (monthMap.get(month) || 0) + (payment.amount || 0));
        if (date.toDateString() === now.toDateString())
            today += payment.amount || 0;
        if (date.getTime() >= weekStart)
            week += payment.amount || 0;
    }
    return {
        adjustments,
        expected,
        collected,
        outstanding,
        rate: rate(collected, expected),
        fullyPaid,
        partial,
        withBalance,
        byClass: [...classTotals.entries()]
            .map(([className, totals]) => ({ className, ...totals, rate: rate(totals.collected, totals.expected) }))
            .sort((a, b) => b.expected - a.expected),
        byMethod: [...methodMap.entries()]
            .map(([method, totals]) => ({ method, ...totals }))
            .sort((a, b) => b.amount - a.amount),
        byMonth: [...monthMap.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([month, amount]) => ({ month, amount })),
        today,
        week,
        students: people.sort((a, b) => b.outstanding - a.outstanding),
    };
}
const STOCK_CATEGORIES = ["Teaching materials", "Office supplies", "Laboratory", "ICT", "Sports", "Maintenance supplies", "Cleaning"];
const OPERATION_CATEGORIES = ["Staff salaries", "Utilities", "Maintenance", "Transportation", "Infrastructure", "Administrative expenses", "Other operations"];
function sumBy(rows, category, field) {
    return rows.filter((row) => row.category === category).reduce((sum, row) => sum + (row[field] || 0), 0);
}
export function buildExpenditure(data, filters) {
    const ledger = data.inventory || { items: [], purchases: [], expenses: [] };
    const items = Array.isArray(ledger.items) ? ledger.items : [];
    const purchases = (ledger.purchases || []).filter((row) => inYear(row.academic_year, filters.year));
    const expenses = (ledger.expenses || []).filter((row) => inYear(row.academic_year, filters.year));
    const approvedPurchases = purchases.filter((row) => row.status === "APPROVED");
    const approvedExpenses = expenses.filter((row) => row.status === "APPROVED");
    const purchaseTotal = approvedPurchases.reduce((sum, row) => sum + (row.total_cost || 0), 0);
    const expenseTotal = approvedExpenses.reduce((sum, row) => sum + (row.amount || 0), 0);
    const seenStock = new Set(STOCK_CATEGORIES);
    const byCategory = STOCK_CATEGORIES.map((category) => {
        const amount = sumBy(approvedPurchases, category, "total_cost");
        return { category, amount, share: rate(amount, purchaseTotal) };
    });
    for (const row of approvedPurchases) {
        if (seenStock.has(row.category))
            continue;
        seenStock.add(row.category);
        const amount = sumBy(approvedPurchases, row.category, "total_cost");
        byCategory.push({ category: row.category, amount, share: rate(amount, purchaseTotal) });
    }
    const seenOperations = new Set(OPERATION_CATEGORIES);
    const operations = OPERATION_CATEGORIES.map((category) => {
        const approved = approvedExpenses.find((row) => row.category === category);
        const recorded = expenses.find((row) => row.category === category);
        return {
            category,
            amount: approved ? approved.amount || 0 : 0,
            status: approved ? "Approved" : recorded ? recorded.status : "No record",
        };
    });
    for (const row of expenses) {
        if (seenOperations.has(row.category))
            continue;
        seenOperations.add(row.category);
        const approved = approvedExpenses.find((item) => item.category === row.category);
        operations.push({
            category: row.category,
            amount: approved ? approved.amount || 0 : 0,
            status: approved ? "Approved" : row.status,
        });
    }
    const monthSpend = new Map();
    for (const row of approvedPurchases) {
        const month = String(row.purchased_on || "").slice(0, 7);
        if (month)
            monthSpend.set(month, (monthSpend.get(month) || 0) + (row.total_cost || 0));
    }
    const purchasesByMonth = [...monthSpend.entries()].sort((a, b) => a[0].localeCompare(b[0])).map(([month, amount]) => ({ month, amount }));
    const lowStock = items.filter((item) => item.quantity_on_hand > 0 && item.quantity_on_hand <= item.minimum_stock).length;
    const outOfStock = items.filter((item) => (item.quantity_on_hand || 0) <= 0).length;
    const tracked = items.length > 0 || (ledger.purchases || []).length > 0 || (ledger.expenses || []).length > 0;
    return {
        tracked,
        items,
        purchaseTotal,
        expenseTotal,
        itemCount: items.length,
        lowStock,
        outOfStock,
        byCategory,
        operations,
        purchasesByMonth,
    };
}
export function buildHealth(population, staff, academics, finance, expenditure) {
    const academic = !academics.scored
        ? { value: "No results", detail: "No approved scores for this filter.", tone: "neutral" }
        : (academics.passRate ?? 0) >= HEALTH.passGood
            ? { value: "Good", detail: `Pass rate ${formatPercent(academics.passRate)}.`, tone: "good" }
            : (academics.passRate ?? 0) >= HEALTH.passWatch
                ? { value: "Monitor", detail: `Pass rate ${formatPercent(academics.passRate)}.`, tone: "watch" }
                : { value: "Needs attention", detail: `Pass rate ${formatPercent(academics.passRate)}.`, tone: "bad" };
    const fees = finance.expected <= 0
        ? { value: "No invoices", detail: "No fee invoices for this year.", tone: "neutral" }
        : (finance.rate ?? 0) >= HEALTH.collectionGood
            ? { value: "Good", detail: `${formatPercent(finance.rate, 1)} collected.`, tone: "good" }
            : (finance.rate ?? 0) >= HEALTH.collectionWatch
                ? { value: "Monitor", detail: `${formatPercent(finance.rate, 1)} collected.`, tone: "watch" }
                : { value: "Needs attention", detail: `${formatPercent(finance.rate, 1)} collected.`, tone: "bad" };
    const enrollment = population.priorNewcomers == null
        ? { value: "Not enough history", detail: "A prior academic year is needed to judge growth.", tone: "neutral" }
        : population.newcomers > population.priorNewcomers
            ? { value: "Growing", detail: `${formatCount(population.newcomers)} new, up from ${formatCount(population.priorNewcomers)}.`, tone: "good" }
            : population.newcomers === population.priorNewcomers
                ? { value: "Stable", detail: `${formatCount(population.newcomers)} new admissions, same as last year.`, tone: "watch" }
                : { value: "Declining", detail: `${formatCount(population.newcomers)} new, down from ${formatCount(population.priorNewcomers)}.`, tone: "bad" };
    const teachers = staff.teaching || 0;
    const ratio = teachers > 0 ? (population.enrolled || 0) / teachers : null;
    const workforce = staff.active <= 0
        ? { value: "Monitor", detail: "No active staff records.", tone: "watch" }
        : ratio == null
            ? { value: "Needs attention", detail: "No teaching staff on record for the enrolled students.", tone: "bad" }
            : ratio <= HEALTH.studentsPerTeacherGood
                ? { value: "Good", detail: `${ratio.toFixed(1)} students per teacher (${formatCount(teachers)} teachers).`, tone: "good" }
                : ratio <= HEALTH.studentsPerTeacherWatch
                    ? { value: "Monitor", detail: `${ratio.toFixed(1)} students per teacher (${formatCount(teachers)} teachers).`, tone: "watch" }
                    : { value: "Needs attention", detail: `${ratio.toFixed(1)} students per teacher (${formatCount(teachers)} teachers).`, tone: "bad" };
    return [
        { id: "academic", label: "Academic performance", ...academic },
        { id: "fees", label: "Fee collection", ...fees },
        { id: "enrollment", label: "Student enrolment", ...enrollment },
        { id: "inventory", label: "Inventory management", ...inventoryHealth(expenditure) },
        { id: "staff", label: "Staff management", ...workforce },
    ];
}
function inventoryHealth(expenditure) {
    if (!expenditure?.tracked)
        return { value: "Not tracked", detail: "Approved purchases are not stored yet.", tone: "neutral" };
    if (expenditure.outOfStock > 0)
        return { value: "Needs attention", detail: `${formatCount(expenditure.outOfStock)} items are out of stock.`, tone: "bad" };
    if (expenditure.lowStock > 0)
        return { value: "Monitor", detail: `${formatCount(expenditure.lowStock)} items are at or below minimum stock.`, tone: "watch" };
    return { value: "Good", detail: `${formatCount(expenditure.itemCount)} items on record. Approved purchases are ${formatMoney(expenditure.purchaseTotal)} FCFA.`, tone: "good" };
}
export function buildAlerts(classes, academics, finance, admissions, expenditure) {
    const alerts = [];
    const months = expenditure?.purchasesByMonth || [];
    if (months.length >= 2) {
        const latest = months[months.length - 1];
        const earlier = months.slice(0, -1);
        const average = earlier.reduce((sum, row) => sum + row.amount, 0) / earlier.length;
        if (average > 0 && latest.amount > average * (1 + HEALTH.spendIncreaseAlert / 100)) {
            alerts.push({
                id: "spend",
                tone: "watch",
                tag: "Inventory",
                href: "/proprietor/inventory",
                title: `Purchases in ${latest.month} are ${formatPercent(((latest.amount - average) / average) * 100)} above the monthly average`,
                detail: `${formatMoney(latest.amount, true)} FCFA against an average of ${formatMoney(Math.round(average), true)} FCFA. The alert threshold is ${HEALTH.spendIncreaseAlert}%.`,
            });
        }
    }
    if (finance.outstanding > 0) {
        alerts.push({
            id: "fees",
            tone: "bad",
            tag: "Finance",
            href: "/proprietor/finance",
            title: `Outstanding school fees: ${formatMoney(finance.outstanding, true)} FCFA`,
            detail: `${formatCount(finance.withBalance)} students still have a balance. Outstanding fees are not cash on hand.`,
        });
    }
    for (const row of classes.rows) {
        if (row.utilization != null && row.utilization >= HEALTH.capacityAlert) {
            alerts.push({
                id: `capacity-${row.className}`,
                tone: "watch",
                tag: "Classes",
                href: `/proprietor/students?class=${encodeURIComponent(row.className)}`,
                title: `${row.className} is at ${formatPercent(row.utilization)} of capacity`,
                detail: `${formatCount(row.total)} enrolled against a capacity of ${formatCount(row.capacity || 0)}.`,
            });
        }
    }
    for (const subject of academics.bySubject) {
        if (subject.scores >= HEALTH.subjectSample && (subject.passRate ?? 100) < HEALTH.subjectAlert) {
            alerts.push({
                id: `subject-${subject.subject}`,
                tone: "watch",
                tag: "Academics",
                href: "/proprietor/academics",
                title: `${subject.subject} pass rate is below ${HEALTH.subjectAlert}%`,
                detail: `Approved scores are passing at ${formatPercent(subject.passRate)}.`,
            });
        }
    }
    if (expenditure?.outOfStock > 0) {
        alerts.push({
            id: "inventory-stock",
            tone: "bad",
            tag: "Inventory",
            href: "/proprietor/inventory",
            title: `${formatCount(expenditure.outOfStock)} inventory items are out of stock`,
            detail: "Quantity on hand is zero. Purchases still waiting for approval are not counted as stock.",
        });
    }
    else if (expenditure?.lowStock > 0) {
        alerts.push({
            id: "inventory-low",
            tone: "watch",
            tag: "Inventory",
            href: "/proprietor/inventory",
            title: `${formatCount(expenditure.lowStock)} inventory items are at or below minimum stock`,
            detail: "These items are still in stock, but they have reached the minimum quantity.",
        });
    }
    if (admissions.pending > 0) {
        alerts.push({
            id: "admissions",
            tone: "info",
            tag: "Admissions",
            href: "/proprietor/admissions",
            title: `${formatCount(admissions.pending)} admission applications are pending`,
            detail: "These applications are not counted as enrolled students.",
        });
    }
    return alerts;
}
export function visibleStudents(data, year, extra) {
    const search = (extra.search || "").trim().toLowerCase();
    return data.students.filter((student) => {
        if (!inYear(student.academic_year, year))
            return false;
        if (extra.className && extra.className !== "all" && (student.class_name || "Unassigned") !== extra.className)
            return false;
        if (extra.gender === "male" && genderOf(student.gender) !== "male")
            return false;
        if (extra.gender === "female" && genderOf(student.gender) !== "female")
            return false;
        if (extra.status === "enrolled" && !isEnrolled(student))
            return false;
        if (extra.status === "pending" && !isPending(student))
            return false;
        if (extra.status === "rejected" && !isRejected(student))
            return false;
        if (extra.status === "graduated" && student.status !== "GRADUATED")
            return false;
        if (extra.status === "transferred" && student.status !== "TRANSFERRED")
            return false;
        if (extra.status === "inactive" && student.status !== "INACTIVE")
            return false;
        if (!search)
            return true;
        return [student.name, student.registration_number, student.class_name, student.phone, student.email]
            .filter(Boolean)
            .some((value) => String(value).toLowerCase().includes(search));
    });
}
function csvCell(value) {
    return value == null ? "" : value;
}
export function buildReports(data, filters, years) {
    const population = buildPopulation(data, filters, years);
    const staff = buildStaff(data, filters);
    const classes = buildClasses(data, filters);
    const academics = buildAcademics(data, filters, years);
    const admissions = buildAdmissions(data, filters);
    const finance = buildFinance(data, filters);
    const expenditure = buildExpenditure(data, filters);
    const yearLabel = filters.year === "all" ? "All years" : filters.year;
    const net = finance.collected - expenditure.purchaseTotal - expenditure.expenseTotal;
    return [
        {
            id: "population",
            group: "Academic",
            title: "Student population",
            description: "Enrolled, withdrawn, graduated and pending students.",
            rows: [
                ["Academic year", yearLabel],
                ["Metric", "Count"],
                ["Enrolled", population.enrolled],
                ["Male enrolled", population.male],
                ["Female enrolled", population.female],
                ["Other / unrecorded gender", population.other],
                ["New admissions", population.newcomers],
                ["Returning", population.returning],
                ["Pending approval", population.pending],
                ["Inactive", population.inactive],
                ["Transferred", population.transferred],
                ["Graduated", population.graduated],
            ],
        },
        {
            id: "gender",
            group: "Academic",
            title: "Male and female distribution",
            description: "Gender split of currently enrolled students.",
            rows: [
                ["Group", "Count", "Share"],
                ["Male", population.male, formatPercent(rate(population.male, population.enrolled))],
                ["Female", population.female, formatPercent(rate(population.female, population.enrolled))],
                ["Other or not recorded", population.other, formatPercent(rate(population.other, population.enrolled))],
            ],
        },
        {
            id: "staff",
            group: "Academic",
            title: "Staff directory",
            description: "Current workforce. Gender is not stored on staff records.",
            rows: [
                ["Name", "Staff ID", "Category", "Role", "Status", "Specialty", "Phone", "Email", "Classes", "Subjects"],
                ...staff.rows.map((row) => [
                    row.name,
                    row.staffId,
                    row.category,
                    formatRole(row.role),
                    row.status,
                    row.specialty || "",
                    row.phone || "",
                    row.email || "",
                    row.classes,
                    row.subjects,
                ]),
            ],
        },
        {
            id: "classes",
            group: "Academic",
            title: "Population per class",
            description: "Enrolment, gender and capacity for the selected year.",
            rows: [
                ["Class", "Male", "Female", "Other", "Total", "Streams", "Capacity", "Utilisation"],
                ...classes.rows.map((row) => [
                    row.className,
                    row.male,
                    row.female,
                    row.other,
                    row.total,
                    row.streams,
                    row.capacity ?? "",
                    formatPercent(row.utilization),
                ]),
            ],
        },
        {
            id: "class-performance",
            group: "Academic",
            title: "Academic performance per class",
            description: "Approved results. A student passes when their average is at least 50%.",
            rows: [
                ["Class", "Average", "Pass rate", "Failure rate", "Highest", "Lowest", "Passed", "Failed"],
                ...academics.byClass.map((row) => [
                    row.className,
                    formatPercent(row.average),
                    formatPercent(row.passRate),
                    formatPercent(row.failRate),
                    formatPercent(row.highest),
                    formatPercent(row.lowest),
                    row.passed,
                    row.failed,
                ]),
            ],
        },
        {
            id: "subjects",
            group: "Academic",
            title: "Subject performance",
            description: "Average and pass rate of approved scores.",
            rows: [
                ["Subject", "Average", "Pass rate", "Failure rate", "Scores"],
                ...academics.bySubject.map((row) => [
                    row.subject,
                    formatPercent(row.average),
                    formatPercent(row.passRate),
                    formatPercent(row.failRate),
                    row.scores,
                ]),
            ],
        },
        {
            id: "terms",
            group: "Academic",
            title: "Termly academic performance",
            description: "School average for each term in the selected filter.",
            rows: [
                ["Term", "Average"],
                ...academics.byTerm.map((row) => [row.label, formatPercent(row.average)]),
            ],
        },
        {
            id: "years",
            group: "Academic",
            title: "Year-on-year academic comparison",
            description: "Whole-school approved results for each academic year.",
            rows: [
                ["Academic year", "Average", "Pass rate"],
                ...academics.byYear.map((row) => [row.year, formatPercent(row.average), formatPercent(row.passRate)]),
            ],
        },
        {
            id: "admissions",
            group: "Academic",
            title: "Admissions per academic year",
            description: "Students recorded on each academic year, excluding rejected applications.",
            rows: [
                ["Academic year", "Students", "Change from previous year"],
                ...admissions.byYear.map((row) => [row.year, row.count, row.change ?? ""]),
            ],
        },
        {
            id: "fees",
            group: "Financial",
            title: "Fee collection",
            description: "Expected, collected and outstanding amounts from invoices.",
            rows: [
                ["Metric", "FCFA"],
                ["Expected", finance.expected],
                ["Collected", finance.collected],
                ["Outstanding", finance.outstanding],
                ["Collection rate", formatPercent(finance.rate, 1)],
                ["Fully paid students", finance.fullyPaid],
                ["Partially paid students", finance.partial],
                ["Students with a balance", finance.withBalance],
            ],
        },
        {
            id: "balances",
            group: "Financial",
            title: "Outstanding fees",
            description: "Student balances. These amounts are not cash available to the school.",
            rows: [
                ["Student", "Class", "Expected", "Collected", "Outstanding", "Status"],
                ...finance.students
                    .filter((student) => student.outstanding > 0)
                    .map((student) => [student.name, student.className, student.expected, student.collected, student.outstanding, student.status]),
            ],
        },
        {
            id: "inventory",
            group: "Financial",
            title: "Inventory expenditure",
            description: expenditure.tracked
                ? "Approved purchases for the selected year. Pending purchases are excluded."
                : "Purchase records are not stored yet, so this report has no amounts.",
            rows: expenditure.tracked
                ? [
                    ["Category", "Amount", "Share"],
                    ...expenditure.byCategory.map((row) => [row.category, row.amount, formatPercent(row.share, 1)]),
                    ["Total approved purchases", expenditure.purchaseTotal, ""],
                ]
                : [
                    ["Category", "Amount", "Status"],
                    ...STOCK_CATEGORIES.map((category) => [category, "", "Not tracked"]),
                ],
        },
        {
            id: "expenditure",
            group: "Financial",
            title: "General expenditure",
            description: expenditure.tracked
                ? "Approved operating costs for the selected year."
                : "Operational costs are not stored yet, so this report has no amounts.",
            rows: expenditure.tracked
                ? [
                    ["Category", "Amount", "Status"],
                    ...expenditure.operations.map((row) => [row.category, row.amount, row.status]),
                    ["Total operational expenditure", expenditure.expenseTotal, ""],
                ]
                : [
                    ["Category", "Amount", "Status"],
                    ...OPERATION_CATEGORIES.map((category) => [category, "", "Not tracked"]),
                ],
        },
        {
            id: "summary",
            group: "Financial",
            title: "Annual financial summary",
            description: expenditure.tracked
                ? "Cash collected, unpaid fees, and approved expenditure for the selected year."
                : "Cash collected is kept separate from unpaid fees. Expenditure is not recorded.",
            rows: [
                ["Metric", "FCFA", "Note"],
                ["Expected fees", finance.expected, "Invoiced amount after the fee schedule"],
                ["Revenue collected", finance.collected, "Cash recorded on invoices"],
                ["Outstanding fees", finance.outstanding, "Not cash available"],
                ["Inventory expenditure", expenditure.tracked ? expenditure.purchaseTotal : "", expenditure.tracked ? "Approved purchases" : "Not tracked"],
                ["Operational expenditure", expenditure.tracked ? expenditure.expenseTotal : "", expenditure.tracked ? "Approved operating costs" : "Not tracked"],
                ["Net operating position", expenditure.tracked ? net : "", expenditure.tracked ? "Collected fees minus approved expenditure" : "Cannot be calculated until expenditure is recorded"],
            ],
        },
    ].map((report) => ({
        ...report,
        rows: report.rows.map((row) => row.map((cell) => csvCell(cell))),
    }));
}
