import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
export function mapSessionUser(raw) {
    return {
        id: raw.id,
        role: raw.role,
        schoolId: raw.school_id ?? null,
        name: raw.name,
        language: raw.language,
        userType: raw.user_type === "PLATFORM" ? "PLATFORM" : "TENANT",
        institutionName: raw.institution_name ?? null,
        institutionTypeCode: raw.institution_type_code ?? null,
        activeInstitutionId: raw.active_institution_id ?? raw.school_id ?? null,
    };
}
export const useAuthStore = create()(persist((set) => ({
    accessToken: null,
    refreshToken: null,
    user: null,
    isAuthenticated: false,
    authorization: null,
    setSession: (accessToken, refreshToken, user) => set({
        accessToken,
        refreshToken,
        user,
        isAuthenticated: true,
    }),
    clearSession: () => set({
        accessToken: null,
        refreshToken: null,
        user: null,
        isAuthenticated: false,
        authorization: null,
    }),
    updateLanguage: (lang) => set((state) => ({
        user: state.user ? { ...state.user, language: lang } : null,
    })),
    setAuthorization: (payload) => set({ authorization: payload }),
}), {
    name: "cbs-auth-storage",
    storage: createJSONStorage(() => localStorage),
}));
