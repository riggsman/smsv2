import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { I18nProvider } from "@/components/providers/i18n-provider";
import AppRoutes from "@/routes.jsx";
import { MaintenanceGate } from "@/components/maintenance/maintenance-gate";
import { DialogHost } from "@/components/ui/dialog-host";
import "@/app/globals.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <I18nProvider>
      <BrowserRouter>
        <MaintenanceGate>
          <AppRoutes />
        </MaintenanceGate>
        <DialogHost />
      </BrowserRouter>
    </I18nProvider>
  </StrictMode>
);
