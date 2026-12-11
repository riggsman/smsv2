import { useLocation, useNavigate, useParams as useRouterParams, useSearchParams as useRouterSearchParams } from "react-router-dom";

export function useRouter() {
  const navigate = useNavigate();
  return {
    push: (href) => navigate(typeof href === "string" ? href : href?.pathname || "/"),
    replace: (href) => navigate(typeof href === "string" ? href : href?.pathname || "/", { replace: true }),
    back: () => navigate(-1),
    refresh: () => window.location.reload(),
    prefetch: () => undefined,
  };
}

export function usePathname() {
  return useLocation().pathname;
}

export function useParams() {
  return useRouterParams();
}

export function useSearchParams() {
  const [params] = useRouterSearchParams();
  return params;
}

export function redirect(url) {
  window.location.assign(url);
}
