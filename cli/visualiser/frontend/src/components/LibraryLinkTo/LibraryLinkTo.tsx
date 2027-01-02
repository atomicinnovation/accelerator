import { Link } from "@tanstack/react-router";
import type React from "react";
import type { LibraryLink } from "../../api/library-document-address";

type LibraryLinkToProps = Omit<React.ComponentPropsWithoutRef<"a">, "href"> & {
  link: LibraryLink;
};

export function LibraryLinkTo({ link, ...anchor }: LibraryLinkToProps) {
  return <Link {...anchor} {...link} />;
}
