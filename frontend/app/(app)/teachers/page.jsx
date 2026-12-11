import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { tx } from "@/lib/i18n/translate";
import { useEffect, useState } from "react";
import { useAuthStore } from "@/lib/store/auth";
import { api } from "@/lib/api/client";
import { readInstitutionAcademicYear } from "@/lib/academic/current-year";
import {
  teacherSchema,
  teacherAssignmentSchema,
  formMasterSchema,
} from "@/lib/validations";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
export default function Teachers() {
  const { user } = useAuthStore();
  const [lang, setLang] = useState(user?.language === "EN" ? "EN" : "FR");
  const [activeTab, setActiveTab] = useState("teachers");
  // State
  const [teachers, setTeachers] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [formMasters, setFormMasters] = useState([]);
  const [myAssignments, setMyAssignments] = useState([]);
  const [error, setError] = useState(null);
  const [createdPassword, setCreatedPassword] = useState(null);
  const [roles, setRoles] = useState([]);
  const [specialties, setSpecialties] = useState([]);
  const [loading, setLoading] = useState(false);
  // Forms
  const teacherForm = useForm({
    resolver: zodResolver(teacherSchema),
    defaultValues: {
      name: "",
      phone: "",
      email: "",
      address: "",
      role_id: "",
      specialty: "",
      status: "ACTIVE",
    },
  });
  const assignmentForm = useForm({
    resolver: zodResolver(teacherAssignmentSchema),
    defaultValues: {
      academicYear: "",
      teacherId: 0,
      subjectId: 0,
      classId: 0,
      streamId: 0,
    },
  });
  const formMasterForm = useForm({
    resolver: zodResolver(formMasterSchema),
    defaultValues: { academicYear: "", classId: 0, streamId: 0, teacherId: 0 },
  });
  useEffect(() => {
    fetchTeachers();
    fetchAssignments();
    fetchFormMasters();
    fetchStaffOptions();
    readInstitutionAcademicYear().then((year) => {
      if (!year)
        return;
      assignmentForm.setValue("academicYear", year);
      formMasterForm.setValue("academicYear", year);
    });
    if (user?.role === "TEACHER") {
      fetchMyAssignments();
    }
  }, []);
  const fetchStaffOptions = async () => {
    try {
      const [rolePayload, subjectRows] = await Promise.all([
        api.get("/institution/roles"),
        api.get("/academic/subjects?limit=1000"),
      ]);
      const staffRoles = (rolePayload?.roles || []).filter(
        (role) =>
          role.status === "ACTIVE" &&
          !["STUDENT", "PARENT", "SUPER_ADMIN"].includes(role.code),
      );
      const subjectNames = [
        ...new Set(
          (subjectRows || [])
            .map((subject) => (subject.name || "").trim())
            .filter(Boolean),
        ),
      ].sort((left, right) => left.localeCompare(right));
      setRoles(staffRoles);
      setSpecialties(subjectNames);
    } catch (e) {
      setError(e.message || "Failed to load roles and specialties");
    }
  };
  const fetchTeachers = async () => {
    try {
      const res = await api.get("/teachers");
      setTeachers(res || []);
      setError(null);
    } catch (e) {
      setError(e.message || "Failed to load teachers");
    }
  };
  const fetchAssignments = async () => {
    try {
      const res = await api.get("/teachers/assignments");
      setAssignments(res || []);
    } catch (e) {
      setError(e.message || "Failed to load assignments");
    }
  };
  const fetchFormMasters = async () => {
    try {
      const res = await api.get("/teachers/form-masters");
      setFormMasters(res || []);
    } catch (e) {
      setError(e.message || "Failed to load form masters");
    }
  };
  const fetchMyAssignments = async () => {
    try {
      const res = await api.get("/teachers/my-assignments");
      setMyAssignments(res || []);
    } catch (e) {
      setError(e.message || "Failed to load my assignments");
    }
  };
  const handleTeacherSubmit = async (values) => {
    try {
      const created = await api.post("/teachers", {
        name: values.name.trim(),
        phone: values.phone.trim(),
        email: values.email?.trim() || null,
        address: values.address?.trim() || null,
        role_id: Number(values.role_id),
        specialty: values.specialty,
        status: values.status || "ACTIVE",
      });
      setCreatedPassword(created?.temporary_password || null);
      teacherForm.reset({
        name: "",
        phone: "",
        email: "",
        address: "",
        role_id: "",
        specialty: "",
        status: "ACTIVE",
      });
      setError(null);
      await fetchTeachers();
    } catch (e) {
      setCreatedPassword(null);
      setError(e.message || "Failed to create teacher");
    }
  };
  const handleAssignmentSubmit = async (values) => {
    try {
      await api.post("/teachers/assignments", values);
      assignmentForm.reset();
      await fetchAssignments();
    } catch (e) {
      setError(e.message || "Failed to create assignment");
    }
  };
  const handleFormMasterSubmit = async (values) => {
    try {
      await api.post("/teachers/form-masters", values);
      formMasterForm.reset();
      await fetchFormMasters();
    } catch (e) {
      setError(e.message || "Failed to create form master");
    }
  };
  const handleDeactivate = async (id) => {
    try {
      await api.delete(`/teachers/${id}`);
      await fetchTeachers();
    } catch (e) {
      setError(e.message || "Failed to deactivate teacher");
    }
  };
  const t = {
    teachers: tx("common.teachers"),
    teacher: tx("common.teacher"),
    assignments: tx("common.assignments"),
    formMasters: tx("common.form-masters"),
    myAssignments: tx("navigation.my-assignments"),
    add: tx("common.add"),
    edit: tx("common.edit"),
    delete: tx("common.deactivate"),
    remove: tx("common.delete"),
    name: tx("common.name"),
    phone: tx("common.phone"),
    email: tx("common.email"),
    address: tx("common.address"),
    role: tx("common.role"),
    specialty: tx("common.specialty"),
    status: tx("common.status"),
    subject: tx("common.subject"),
    class: tx("common.class"),
    stream: tx("common.stream"),
    year: tx("common.year"),
    user: tx("common.user"),
    actions: tx("common.actions"),
    noData: tx("common.no-data"),
    active: tx("common.active"),
    inactive: tx("common.inactive"),
  };
  return _jsxs("div", {
    className: "space-y-6",
    children: [
      _jsxs("div", {
        children: [
          _jsx("h1", {
            className: "text-2xl font-bold",
            children: tx("common.teacher-management"),
          }),
          _jsx("p", {
            className: "text-gray-600",
            children: tx(
              "common.manage-teachers-their-assignments-and-form-masters",
            ),
          }),
        ],
      }),
      error &&
        _jsx(Alert, {
          variant: "destructive",
          children: _jsx(AlertDescription, { children: error }),
        }),
      _jsx("div", {
        className: "flex gap-2",
        children: [
          "teachers",
          "assignments",
          "form-masters",
          "my-assignments",
        ].map((tab) =>
          _jsx(
            Button,
            {
              onClick: () => setActiveTab(tab),
              variant: activeTab === tab ? "default" : "outline",
              disabled: tab === "my-assignments" && user?.role !== "TEACHER",
              className: "text-sm",
              children: {
                teachers: t.teachers,
                assignments: t.assignments,
                "form-masters": t.formMasters,
                "my-assignments": t.myAssignments,
              }[tab],
            },
            tab,
          ),
        ),
      }),
      activeTab === "teachers" &&
        _jsxs("div", {
          className: "grid grid-cols-1 lg:grid-cols-2 gap-6",
          children: [
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsx(CardTitle, { children: t.teachers }),
                }),
                _jsx(CardContent, {
                  className: "overflow-x-auto",
                  children: _jsxs("table", {
                    className: "w-full text-sm",
                    children: [
                      _jsx("thead", {
                        children: _jsxs("tr", {
                          className: "border-b",
                          children: [
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.name,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.phone,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.role,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.specialty,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.status,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.actions,
                            }),
                          ],
                        }),
                      }),
                      _jsx("tbody", {
                        children:
                          teachers.length === 0
                            ? _jsx("tr", {
                                children: _jsx("td", {
                                  colSpan: 6,
                                  className: "text-center py-4 text-gray-500",
                                  children: t.noData,
                                }),
                              })
                            : teachers.map((tch) =>
                                _jsxs(
                                  "tr",
                                  {
                                    className: "border-b",
                                    children: [
                                      _jsx("td", {
                                        className: "py-2",
                                        children: tch.name || tch.user?.name || tch.id,
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: tch.phone || "-",
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: tch.role || "-",
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: tch.specialty || "-",
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: _jsx(Badge, {
                                          variant:
                                            tch.status === "ACTIVE"
                                              ? "default"
                                              : "secondary",
                                          children:
                                            tch.status === "ACTIVE"
                                              ? t.active
                                              : t.inactive,
                                        }),
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: _jsx(Button, {
                                          variant: "ghost",
                                          size: "sm",
                                          type: "button",
                                          disabled: tch.status !== "ACTIVE",
                                          onClick: () =>
                                            handleDeactivate(tch.id),
                                          children:
                                            tch.status === "ACTIVE"
                                              ? t.delete
                                              : t.inactive,
                                        }),
                                      }),
                                    ],
                                  },
                                  tch.id,
                                ),
                              ),
                      }),
                    ],
                  }),
                }),
              ],
            }),
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsxs(CardTitle, {
                    children: [t.add, " ", t.teachers],
                  }),
                }),
                _jsx(CardContent, {
                  children: _jsxs("form", {
                    onSubmit: teacherForm.handleSubmit(handleTeacherSubmit),
                    className: "space-y-4",
                    children: [
                      createdPassword &&
                        _jsx(Alert, {
                          children: _jsxs(AlertDescription, {
                            children: [
                              tx("auth.temporary-password"),
                              ": ",
                              createdPassword,
                            ],
                          }),
                        }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-name", children: t.name }),
                          _jsx(Input, {
                            id: "teacher-name",
                            ...teacherForm.register("name"),
                          }),
                          teacherForm.formState.errors.name &&
                            _jsx("p", {
                              className: "text-sm text-red-600",
                              children: teacherForm.formState.errors.name.message,
                            }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-phone", children: t.phone }),
                          _jsx(Input, {
                            id: "teacher-phone",
                            ...teacherForm.register("phone"),
                          }),
                          teacherForm.formState.errors.phone &&
                            _jsx("p", {
                              className: "text-sm text-red-600",
                              children: teacherForm.formState.errors.phone.message,
                            }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-email", children: t.email }),
                          _jsx(Input, {
                            id: "teacher-email",
                            type: "email",
                            ...teacherForm.register("email"),
                          }),
                          teacherForm.formState.errors.email &&
                            _jsx("p", {
                              className: "text-sm text-red-600",
                              children: teacherForm.formState.errors.email.message,
                            }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-address", children: t.address }),
                          _jsx(Input, {
                            id: "teacher-address",
                            ...teacherForm.register("address"),
                          }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-role", children: t.role }),
                          _jsxs("select", {
                            id: "teacher-role",
                            className:
                              "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
                            ...teacherForm.register("role_id"),
                            children: [
                              _jsx("option", { value: "", children: t.role }),
                              roles.map((role) =>
                                _jsx(
                                  "option",
                                  { value: role.id, children: role.name },
                                  role.id,
                                ),
                              ),
                            ],
                          }),
                          teacherForm.formState.errors.role_id &&
                            _jsx("p", {
                              className: "text-sm text-red-600",
                              children: teacherForm.formState.errors.role_id.message,
                            }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-specialty", children: t.specialty }),
                          _jsxs("select", {
                            id: "teacher-specialty",
                            className:
                              "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
                            ...teacherForm.register("specialty"),
                            children: [
                              _jsx("option", { value: "", children: t.specialty }),
                              specialties.map((specialty) =>
                                _jsx(
                                  "option",
                                  { value: specialty, children: specialty },
                                  specialty,
                                ),
                              ),
                            ],
                          }),
                          teacherForm.formState.errors.specialty &&
                            _jsx("p", {
                              className: "text-sm text-red-600",
                              children: teacherForm.formState.errors.specialty.message,
                            }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { htmlFor: "teacher-status", children: t.status }),
                          _jsxs("select", {
                            id: "teacher-status",
                            className:
                              "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm",
                            ...teacherForm.register("status"),
                            children: [
                              _jsx("option", { value: "ACTIVE", children: t.active }),
                              _jsx("option", { value: "INACTIVE", children: t.inactive }),
                            ],
                          }),
                        ],
                      }),
                      _jsx(Button, {
                        type: "submit",
                        className: "w-full",
                        children: [t.add, " ", t.teacher],
                      }),
                    ],
                  }),
                }),
              ],
            }),
          ],
        }),
      activeTab === "assignments" &&
        _jsxs("div", {
          className: "grid grid-cols-1 lg:grid-cols-2 gap-6",
          children: [
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsx(CardTitle, { children: t.assignments }),
                }),
                _jsx(CardContent, {
                  className: "overflow-x-auto",
                  children: _jsxs("table", {
                    className: "w-full text-sm",
                    children: [
                      _jsx("thead", {
                        children: _jsxs("tr", {
                          className: "border-b",
                          children: [
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.teacher,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.subject,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.class,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.stream,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.year,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.actions,
                            }),
                          ],
                        }),
                      }),
                      _jsx("tbody", {
                        children:
                          assignments.length === 0
                            ? _jsx("tr", {
                                children: _jsx("td", {
                                  colSpan: 6,
                                  className: "text-center py-4 text-gray-500",
                                  children: t.noData,
                                }),
                              })
                            : assignments.map((a) =>
                                _jsxs(
                                  "tr",
                                  {
                                    className: "border-b",
                                    children: [
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", a.teacher_id],
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", a.subject_id],
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", a.class_id],
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", a.stream_id],
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: a.academic_year,
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: [
                                          _jsx(Button, {
                                            variant: "ghost",
                                            size: "sm",
                                            type: "button",
                                            "aria-label": `${t.edit} ${t.assignments}`,
                                            children: t.edit,
                                          }),
                                          " ",
                                          _jsx(Button, {
                                            variant: "destructive",
                                            size: "sm",
                                            type: "button",
                                            "aria-label": `${t.remove} ${t.assignments}`,
                                            onClick: () =>
                                              api.delete(
                                                `/teachers/assignments/${a.id}`,
                                              ),
                                            children: t.remove,
                                          }),
                                        ],
                                      }),
                                    ],
                                  },
                                  a.id,
                                ),
                              ),
                      }),
                    ],
                  }),
                }),
              ],
            }),
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsxs(CardTitle, {
                    children: [t.add, " ", t.assignments],
                  }),
                }),
                _jsx(CardContent, {
                  children: _jsxs("form", {
                    onSubmit: assignmentForm.handleSubmit(
                      handleAssignmentSubmit,
                    ),
                    className: "space-y-4",
                    children: [
                      _jsxs("div", {
                        className: "grid grid-cols-2 gap-4",
                        children: [
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.teacher, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...assignmentForm.register("teacherId"),
                              }),
                            ],
                          }),
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.subject, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...assignmentForm.register("subjectId"),
                              }),
                            ],
                          }),
                        ],
                      }),
                      _jsxs("div", {
                        className: "grid grid-cols-2 gap-4",
                        children: [
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.class, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...assignmentForm.register("classId"),
                              }),
                            ],
                          }),
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.stream, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...assignmentForm.register("streamId"),
                              }),
                            ],
                          }),
                        ],
                      }),
                      _jsxs("div", {
                        children: [
                          _jsx(Label, { children: t.year }),
                          _jsx(Input, {
                            ...assignmentForm.register("academicYear"),
                            placeholder: "2026-2027",
                          }),
                        ],
                      }),
                      _jsx(Button, {
                        type: "submit",
                        className: "w-full",
                        children: [t.add, " ", t.assignments],
                      }),
                    ],
                  }),
                }),
              ],
            }),
          ],
        }),
      activeTab === "form-masters" &&
        _jsxs("div", {
          className: "grid grid-cols-1 lg:grid-cols-2 gap-6",
          children: [
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsx(CardTitle, { children: t.formMasters }),
                }),
                _jsx(CardContent, {
                  className: "overflow-x-auto",
                  children: _jsxs("table", {
                    className: "w-full text-sm",
                    children: [
                      _jsx("thead", {
                        children: _jsxs("tr", {
                          className: "border-b",
                          children: [
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.teacher,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.class,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.stream,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.year,
                            }),
                            _jsx("th", {
                              className: "text-left pb-2",
                              children: t.actions,
                            }),
                          ],
                        }),
                      }),
                      _jsx("tbody", {
                        children:
                          formMasters.length === 0
                            ? _jsx("tr", {
                                children: _jsx("td", {
                                  colSpan: 5,
                                  className: "text-center py-4 text-gray-500",
                                  children: t.noData,
                                }),
                              })
                            : formMasters.map((fm) =>
                                _jsxs(
                                  "tr",
                                  {
                                    className: "border-b",
                                    children: [
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", fm.teacher_id],
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", fm.class_id],
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: ["#", fm.stream_id],
                                      }),
                                      _jsx("td", {
                                        className: "py-2",
                                        children: fm.academic_year,
                                      }),
                                      _jsxs("td", {
                                        className: "py-2",
                                        children: [
                                          _jsx(Button, {
                                            variant: "ghost",
                                            size: "sm",
                                            type: "button",
                                            "aria-label": `${t.edit} ${t.formMasters}`,
                                            children: t.edit,
                                          }),
                                          " ",
                                          _jsx(Button, {
                                            variant: "destructive",
                                            size: "sm",
                                            type: "button",
                                            "aria-label": `${t.remove} ${t.formMasters}`,
                                            onClick: () =>
                                              api.delete(
                                                `/teachers/form-masters/${fm.id}`,
                                              ),
                                            children: t.remove,
                                          }),
                                        ],
                                      }),
                                    ],
                                  },
                                  fm.id,
                                ),
                              ),
                      }),
                    ],
                  }),
                }),
              ],
            }),
            _jsxs(Card, {
              children: [
                _jsx(CardHeader, {
                  children: _jsxs(CardTitle, {
                    children: [t.add, " ", t.formMasters],
                  }),
                }),
                _jsx(CardContent, {
                  children: _jsxs("form", {
                    onSubmit: formMasterForm.handleSubmit(
                      handleFormMasterSubmit,
                    ),
                    className: "space-y-4",
                    children: [
                      _jsxs("div", {
                        className: "grid grid-cols-2 gap-4",
                        children: [
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.teacher, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...formMasterForm.register("teacherId"),
                              }),
                            ],
                          }),
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.class, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...formMasterForm.register("classId"),
                              }),
                            ],
                          }),
                        ],
                      }),
                      _jsxs("div", {
                        className: "grid grid-cols-2 gap-4",
                        children: [
                          _jsxs("div", {
                            children: [
                              _jsxs(Label, { children: [t.stream, " ID"] }),
                              _jsx(Input, {
                                type: "number",
                                ...formMasterForm.register("streamId"),
                              }),
                            ],
                          }),
                          _jsxs("div", {
                            children: [
                              _jsx(Label, { children: t.year }),
                              _jsx(Input, {
                                ...formMasterForm.register("academicYear"),
                                placeholder: "2026-2027",
                              }),
                            ],
                          }),
                        ],
                      }),
                      _jsx(Button, {
                        type: "submit",
                        className: "w-full",
                        children: [t.add, " ", t.formMasters],
                      }),
                    ],
                  }),
                }),
              ],
            }),
          ],
        }),
      activeTab === "my-assignments" &&
        _jsx("div", {
          className: "grid grid-cols-1 lg:grid-cols-2 gap-6",
          children: _jsxs(Card, {
            children: [
              _jsx(CardHeader, {
                children: _jsx(CardTitle, { children: t.myAssignments }),
              }),
              _jsx(CardContent, {
                className: "overflow-x-auto",
                children: _jsxs("table", {
                  className: "w-full text-sm",
                  children: [
                    _jsx("thead", {
                      children: _jsxs("tr", {
                        className: "border-b",
                        children: [
                          _jsx("th", {
                            className: "text-left pb-2",
                            children: t.subject,
                          }),
                          _jsx("th", {
                            className: "text-left pb-2",
                            children: t.class,
                          }),
                          _jsx("th", {
                            className: "text-left pb-2",
                            children: t.stream,
                          }),
                          _jsx("th", {
                            className: "text-left pb-2",
                            children: t.year,
                          }),
                        ],
                      }),
                    }),
                    _jsx("tbody", {
                      children:
                        myAssignments.length === 0
                          ? _jsx("tr", {
                              children: _jsx("td", {
                                colSpan: 4,
                                className: "text-center py-4 text-gray-500",
                                children: t.noData,
                              }),
                            })
                          : myAssignments.map((a) =>
                              _jsxs(
                                "tr",
                                {
                                  className: "border-b",
                                  children: [
                                    _jsxs("td", {
                                      className: "py-2",
                                      children: ["#", a.subject_id],
                                    }),
                                    _jsxs("td", {
                                      className: "py-2",
                                      children: ["#", a.class_id],
                                    }),
                                    _jsxs("td", {
                                      className: "py-2",
                                      children: ["#", a.stream_id],
                                    }),
                                    _jsx("td", {
                                      className: "py-2",
                                      children: a.academic_year,
                                    }),
                                  ],
                                },
                                a.id,
                              ),
                            ),
                    }),
                  ],
                }),
              }),
            ],
          }),
        }),
    ],
  });
}
