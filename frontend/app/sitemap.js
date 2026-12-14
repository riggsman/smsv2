import { getSiteUrl } from "@/lib/site-url";

export default function sitemap() {
  const siteUrl = getSiteUrl();
  const now = new Date();
  const routes = ["/", "/login", "/register"];
  return routes.map((route) => ({
    url: `${siteUrl}${route}`,
    lastModified: now,
    changeFrequency: route === "/" ? "weekly" : "monthly",
    priority: route === "/" ? 1 : 0.7,
  }));
}
