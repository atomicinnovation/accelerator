import type { ReactNode } from "react";
import { LibraryLinkTo } from "../../../components/LibraryLinkTo/LibraryLinkTo";
import { useSetUrl } from "./set-url";

interface SetUrlLinkProps {
  className?: string;
  children: ReactNode;
}

export function SetUrlLink({ className, children }: SetUrlLinkProps) {
  const { link, releaseDefault } = useSetUrl();
  return (
    <LibraryLinkTo link={link} className={className} onClick={releaseDefault}>
      {children}
    </LibraryLinkTo>
  );
}
