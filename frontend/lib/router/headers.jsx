export async function cookies() {
  const jar = new Map();
  if (typeof document !== "undefined") {
    for (const part of document.cookie.split(";")) {
      const [name, ...rest] = part.trim().split("=");
      if (name) jar.set(name, decodeURIComponent(rest.join("=")));
    }
  }
  return {
    has: (name) => jar.has(name),
    get: (name) => (jar.has(name) ? { name, value: jar.get(name) } : undefined),
  };
}
