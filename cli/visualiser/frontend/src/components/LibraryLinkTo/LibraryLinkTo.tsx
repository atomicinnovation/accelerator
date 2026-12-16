import { Link } from "@tanstack/react-router";
import type React from "react";
import {
  isSetMemberLink,
  type LibraryLink,
} from "../../api/library-document-address";

type LibraryLinkToProps = Omit<React.ComponentPropsWithoutRef<"a">, "href"> & {
  link: LibraryLink;
};

export function LibraryLinkTo({ link, ...anchor }: LibraryLinkToProps) {
  return isSetMemberLink(link) ? (
    <Link {...anchor} {...link} />
  ) : (
    <Link {...anchor} {...link} />
  );
}
