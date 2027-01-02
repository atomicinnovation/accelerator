import { useMatches, useRouter } from "@tanstack/react-router";
import { rootRouteId } from "@tanstack/router-core";
import type { MouseEvent } from "react";
import { Icon } from "../Icon/Icon";
import styles from "./Breadcrumbs.module.css";
import { NO_CRUMB } from "./no-crumb";

type Match = ReturnType<typeof useMatches>[number];
type CrumbMatch = Omit<Match, "loaderData"> & {
  loaderData: { crumb: string };
};

function crumbOf(m: Match): unknown {
  return (m.loaderData as { crumb?: unknown } | null | undefined)?.crumb;
}

function declaresCrumb(m: Match): boolean {
  return typeof crumbOf(m) === "string";
}

function showsCrumb(m: Match): m is CrumbMatch {
  const crumb = crumbOf(m);
  return typeof crumb === "string" && crumb !== NO_CRUMB;
}

export function Breadcrumbs() {
  const matches = useMatches();
  const router = useRouter();

  if (import.meta.env.DEV) {
    for (const m of matches) {
      if (
        m.status === "success" &&
        m.routeId !== rootRouteId &&
        !declaresCrumb(m)
      ) {
        console.warn(
          `[Breadcrumbs] Route ${m.routeId} has no loaderData.crumb. ` +
            `Did you forget to use withCrumb()? ` +
            `To show no crumb on purpose, resolve the crumb to NO_CRUMB.`,
        );
      }
    }
  }

  const crumbs = matches.filter(showsCrumb) as unknown as CrumbMatch[];
  if (crumbs.length === 0) return null;

  const handleClick = (pathname: string) => (e: MouseEvent) => {
    // Allow modifier-click (cmd/ctrl/middle/shift) to open in a new
    // tab via the native href; intercept plain left-click for SPA navigation.
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    router.navigate({ to: pathname as never });
  };

  return (
    <nav className={styles.breadcrumbs} aria-label="Breadcrumb">
      <ol className={styles.list}>
        {crumbs.map((m, i) => {
          const isLast = i === crumbs.length - 1;
          return (
            <li key={m.id} className={styles.crumb} title={m.loaderData.crumb}>
              {i > 0 && (
                <Icon name="chevron-right" size={12} className={styles.sep} />
              )}
              {isLast ? (
                <span className={styles.current} aria-current="page">
                  {m.loaderData.crumb}
                </span>
              ) : (
                <a
                  href={m.pathname}
                  onClick={handleClick(m.pathname)}
                  className={styles.link}
                >
                  {m.loaderData.crumb}
                </a>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
