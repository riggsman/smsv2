import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

const root = path.dirname(fileURLToPath(import.meta.url));

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, root, "");
  const apiUrl = env.VITE_API_URL || env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

  return {
    plugins: [react()],
    resolve: {
      alias: {
        "@": root,
        "next/link": path.join(root, "lib/router/link.jsx"),
        "next/navigation": path.join(root, "lib/router/navigation.jsx"),
        "next/dynamic": path.join(root, "lib/router/dynamic.jsx"),
        "next/headers": path.join(root, "lib/router/headers.jsx"),
        "react-router-dom": path.join(root, "lib/router/react-router-dom.jsx"),
      },
    },
    define: {
      "process.env.NEXT_PUBLIC_API_URL": JSON.stringify(apiUrl),
    },
    server: {
      host: true,
      port: 3000,
      strictPort: false,
      watch: {
        ignored: ["**/.next/**", "**/dist/**"],
      },
    },
  };
});
