import type { PageEntry } from "../../../api/types";

export function isOpenWithin(
  entry: PageEntry,
  openPath: string | null,
): boolean {
  if (openPath === null) return false;
  return (
    entry.href === openPath ||
    entry.children.some((child) => isOpenWithin(child, openPath))
  );
}
