import { lazy, Suspense } from "react";

function moduleWithDefault(loader) {
  return () =>
    Promise.resolve()
      .then(loader)
      .then((loaded) => {
        if (loaded && typeof loaded === "object" && loaded.default != null) {
          return loaded;
        }
        return { default: loaded };
      });
}

export default function dynamic(loader, options = {}) {
  const LazyComponent = lazy(moduleWithDefault(loader));
  const Loading = options.loading;

  function DynamicComponent(props) {
    return (
      <Suspense fallback={Loading ? <Loading /> : null}>
        <LazyComponent {...props} />
      </Suspense>
    );
  }

  return DynamicComponent;
}
