import { jsx as _jsx, jsxs as _jsxs } from "react/jsx-runtime";
import { useProprietor } from "./context";
import styles from "./proprietor.module.css";
import { HEALTH, PASS_PERCENT } from "./analytics";
import { Card, CardHead, DetailGrid, Empty, PageHead } from "./ui";
import { HealthThresholdsCard } from "./health-thresholds";
export function SettingsView() {
    const { data } = useProprietor();
    const profile = data.profile;
    return (_jsxs("div", { className: styles.section, children: [_jsx(PageHead, { eyebrow: "School profile", title: "Proprietor settings", subtitle: "School details are shown here for reference. Changing the profile, fee rules or staff records stays with the school administration." }), _jsxs("div", { className: styles.gridEven, children: [_jsxs(Card, { children: [_jsx(CardHead, { title: "School profile", subtitle: "Read only" }), !profile ? _jsx(Empty, { children: "The school profile could not be loaded." }) : (_jsx(DetailGrid, { rows: [
                                    { label: "School", value: profile.name },
                                    { label: "Code", value: profile.code || "—" },
                                    { label: "Type", value: profile.institution_type_name || "—" },
                                    { label: "Section", value: profile.section },
                                    { label: "Status", value: profile.status },
                                    { label: "City", value: profile.city || "—" },
                                    { label: "Address", value: profile.address || "—" },
                                    { label: "Phone", value: profile.phone || "—" },
                                    { label: "Email", value: profile.email || "—" },
                                    { label: "Motto", value: profile.motto || "—" },
                                    { label: "Language", value: profile.language },
                                    { label: "Timezone", value: profile.timezone },
                                ] }))] }), _jsx(HealthThresholdsCard, {})] })] }));
}
