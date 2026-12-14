import { getSiteUrl } from "@/lib/site-url";

export default function robots() {
  const siteUrl = getSiteUrl();
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/login", "/register"],
        disallow: ["/api/", "/dashboard", "/platform", "/institution", "/portal", "/proprietor", "/academics", "/academic", "/admission", "/attendance", "/audit", "/fees", "/inventory", "/notifications", "/parent", "/promotion", "/reports", "/student", "/subscription", "/teacher", "/teachers", "/timetable", "/transcripts", "/university", "/users", "/school", "/principal", "/report-cards"],
      },
    ],
    sitemap: `${siteUrl}/sitemap.xml`,
    host: siteUrl,
  };
}
