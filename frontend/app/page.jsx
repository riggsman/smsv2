import { useEffect, useState } from "react";
import { Navigate } from "react-router-dom";
import { useAuthStore } from "@/lib/store/auth";
import AppLoading from "@/app/(app)/loading.jsx";

export default function Page() {
  const token = useAuthStore((state) => state.accessToken);
  const [ready, setReady] = useState(() => useAuthStore.persist.hasHydrated());

  useEffect(() => {
    if (useAuthStore.persist.hasHydrated()) {
      setReady(true);
      return undefined;
    }
    return useAuthStore.persist.onFinishHydration(() => setReady(true));
  }, []);

  if (!ready) return <AppLoading />;
  return <Navigate to={token ? "/dashboard" : "/login"} replace />;
}
