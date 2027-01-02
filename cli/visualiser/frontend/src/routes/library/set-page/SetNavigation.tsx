import type { ReactNode } from "react";
import type { DocTypeKey, PageHeader } from "../../../api/types";
import { SetHeader } from "./SetHeader";

interface SetNavigationProps {
  type: DocTypeKey;
  header: PageHeader;
  children: ReactNode;
}

export function SetNavigation({ type, header, children }: SetNavigationProps) {
  return (
    <nav aria-label="Set navigation">
      <SetHeader type={type} header={header} />
      {children}
    </nav>
  );
}
