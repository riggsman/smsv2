import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const RouterContext = createContext(null);
const ParamsContext = createContext({});
const OutletContext = createContext(null);

function useRouterState() {
  const value = useContext(RouterContext);
  if (!value) throw new Error("This component must be rendered inside a router.");
  return value;
}

export function BrowserRouter({ children }) {
  const read = () => ({ pathname: window.location.pathname, search: window.location.search, hash: window.location.hash });
  const [location, setLocation] = useState(read);

  const navigate = useCallback((to, options = {}) => {
    if (typeof to === "number") {
      window.history.go(to);
      return;
    }
    const url = new URL(to, window.location.href);
    const next = `${url.pathname}${url.search}${url.hash}`;
    if (options.replace) window.history.replaceState({}, "", next);
    else window.history.pushState({}, "", next);
    setLocation({ pathname: url.pathname, search: url.search, hash: url.hash });
  }, []);

  useEffect(() => {
    const onPop = () => setLocation(read());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const value = useMemo(() => ({ location, navigate }), [location, navigate]);
  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>;
}

export function useNavigate() {
  return useRouterState().navigate;
}

export function useLocation() {
  return useRouterState().location;
}

export function useParams() {
  return useContext(ParamsContext);
}

export function useSearchParams() {
  const { search } = useLocation();
  const params = useMemo(() => new URLSearchParams(search), [search]);
  return [params, () => undefined];
}

export function Link({ to = "/", replace = false, children, ...rest }) {
  const navigate = useNavigate();
  return (
    <a
      href={to}
      {...rest}
      onClick={(event) => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        navigate(to, { replace });
      }}
    >
      {children}
    </a>
  );
}

export function Navigate({ to, replace = false }) {
  const navigate = useNavigate();
  useEffect(() => {
    navigate(to, { replace });
  }, [navigate, replace, to]);
  return null;
}

export function Outlet() {
  return useContext(OutletContext);
}

export function Route() {
  return null;
}

function matchPath(pattern, pathname) {
  if (pattern === "*") return { params: {}, score: -1 };
  const expected = pattern.split("/").filter(Boolean);
  const actual = pathname.split("/").filter(Boolean);
  if (pattern === "/") return actual.length === 0 ? { params: {}, score: 1 } : null;
  if (expected.length !== actual.length) return null;
  const params = {};
  let score = expected.length * 10;
  for (let index = 0; index < expected.length; index += 1) {
    if (expected[index].startsWith(":")) params[expected[index].slice(1)] = decodeURIComponent(actual[index]);
    else if (expected[index] !== actual[index]) return null;
    else score += 5;
  }
  return { params, score };
}

function collect(children, parents, routes) {
  children = Array.isArray(children) ? children : [children];
  for (const child of children) {
    if (!child || child.type !== Route) continue;
    const chain = child.props.element ? [...parents, child.props.element] : parents;
    if (child.props.path) routes.push({ path: child.props.path, chain });
    if (child.props.children) collect(child.props.children, chain, routes);
  }
}

function renderChain(chain, index, params) {
  if (index >= chain.length) return null;
  return (
    <ParamsContext.Provider value={params}>
      <OutletContext.Provider value={renderChain(chain, index + 1, params)}>
        {chain[index]}
      </OutletContext.Provider>
    </ParamsContext.Provider>
  );
}

export function Routes({ children }) {
  const { pathname } = useLocation();
  const routes = [];
  collect(children, [], routes);
  let best = null;
  for (const route of routes) {
    const matched = matchPath(route.path, pathname);
    if (matched && (!best || matched.score > best.score)) best = { ...matched, chain: route.chain };
  }
  if (!best) return null;
  return renderChain(best.chain, 0, best.params);
}
