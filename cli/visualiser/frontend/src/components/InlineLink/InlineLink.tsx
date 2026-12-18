import { Link } from "@tanstack/react-router";
import type React from "react";
import styles from "./InlineLink.module.css";

type InlineLinkProps = Omit<
  React.ComponentPropsWithoutRef<"a">,
  "href" | "className"
> & {
  href: string;
};

function isRoutedTarget(href: string): boolean {
  return (
    href.startsWith("/") &&
    !href.startsWith("//") &&
    !href.startsWith("/api/") &&
    !/[?#]/.test(href)
  );
}

export function InlineLink({ href, ...anchor }: InlineLinkProps) {
  if (isRoutedTarget(href)) {
    return <Link {...anchor} to={href} className={styles.inlineLink} />;
  }
  return <a {...anchor} href={href} className={styles.inlineLink} />;
}
