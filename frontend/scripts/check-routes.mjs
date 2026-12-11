#!/usr/bin/env node
/**
 * Warm and verify app routes against an already-running server.
 *
 * Usage:
 *   npm run check:routes
 *   BASE_URL=http://127.0.0.1:3000 AUTH_COOKIE="access_token=..." npm run check:routes
 *
 * Start the server separately (`npm run dev` or `npm run build && npm run start`).
 * This script never starts or restarts the server, so Next keeps its compiled cache warm.
 */

const baseUrl = (process.env.BASE_URL || "http://127.0.0.1:3000").replace(/\/$/, "");
const authCookie = process.env.AUTH_COOKIE || "access_token=route-warmup";
const concurrency = Math.max(1, Number(process.env.CONCURRENCY || 4));

const routes = [
  "/dashboard",
  "/admission",
  "/teachers",
  "/academic",
  "/academics",
  "/academics/term-locks",
  "/attendance",
  "/timetable/personal",
  "/fees/invoices",
  "/fees/structures",
  "/fees/cash-payments",
  "/promotion",
  "/transcripts",
  "/subscription",
  "/student/performance",
  "/teacher/marks",
  "/principal/approvals",
  "/reports",
  "/audit",
  "/institution/profile",
  "/institution/features",
  "/institution/roles",
  "/institution/permissions",
  "/institution/settings",
  "/institution/memberships",
  "/platform/schools",
  "/platform/invitations",
  "/platform/notifications",
  "/platform/academic-calendar",
  "/platform/institution-types",
  "/platform/modules",
  "/platform/permissions",
  "/platform/roles",
  "/platform/authorization",
  "/platform/configuration",
  "/platform/subscriptions",
];

async function checkServer() {
  try {
    await fetch(baseUrl, { method: "GET", redirect: "manual" });
  } catch {
    console.error(`Server not reachable at ${baseUrl}.`);
    console.error("Start it first: npm run dev (or npm run build then npm run start).");
    process.exit(1);
  }
}

async function warm(route) {
  const started = Date.now();
  try {
    const response = await fetch(`${baseUrl}${route}`, {
      headers: { cookie: authCookie },
      redirect: "manual",
    });
    return {
      route,
      status: response.status,
      location: response.headers.get("location") || "",
      ms: Date.now() - started,
    };
  } catch (error) {
    return { route, status: "ERR", ms: Date.now() - started, error: error.message };
  }
}

await checkServer();

const results = [];
let nextIndex = 0;

async function worker() {
  while (nextIndex < routes.length) {
    const route = routes[nextIndex++];
    const result = await warm(route);
    results.push(result);
    const suffix = result.error
      ? ` ${result.error}`
      : result.location
        ? ` -> ${result.location}`
        : "";
    console.log(`${String(result.status).padEnd(4)} ${route} ${result.ms}ms${suffix}`);
  }
}

await Promise.all(
  Array.from({ length: Math.min(concurrency, routes.length) }, () => worker())
);

const failed = results.filter(
  (result) => typeof result.status !== "number" || result.status >= 300
);

if (failed.length > 0) {
  console.error(`\n${failed.length} route(s) failed.`);
  console.error("A redirect here usually means the auth cookie was rejected.");
  process.exit(1);
}

console.log(`\nAll ${results.length} routes OK.`);
