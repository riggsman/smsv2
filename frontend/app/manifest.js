import { getSiteUrl } from "@/lib/site-url";

export default function manifest() {
  return {
    name: "CBS School Management System",
    short_name: "CBS SMS",
    description: "Cameroon bilingual school management platform for administration, academics, fees, attendance, and communication.",
    start_url: "/",
    display: "standalone",
    background_color: "#f9fafb",
    theme_color: "#0f766e",
    lang: "fr",
    icons: [
      {
        src: "/favicon.ico",
        sizes: "any",
        type: "image/x-icon",
      },
    ],
  };
}
