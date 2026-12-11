import { Link as RouterLink } from "react-router-dom";

export default function Link({ href = "/", replace = false, children, prefetch: _prefetch, scroll: _scroll, ...rest }) {
  const to = typeof href === "string" ? href : href?.pathname || "/";
  return (
    <RouterLink to={to} replace={replace} {...rest}>
      {children}
    </RouterLink>
  );
}
