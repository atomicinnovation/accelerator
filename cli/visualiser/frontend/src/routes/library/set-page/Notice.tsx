import type { ReactNode } from "react";
import { libraryHref } from "../../../api/library-document-address";
import type { PageLink, PageNotice } from "../../../api/types";
import { Icon } from "../../../components/Icon/Icon";
import { InlineLink } from "../../../components/InlineLink/InlineLink";
import styles from "./Notice.module.css";
import { PageText } from "./PageText";
import { useLinkToMember } from "./set-member-links";
import { noticeToneOf } from "./tolerance";

interface NoticeProps {
  notice: PageNotice;
  children?: ReactNode;
}

export function Notice({ notice, children }: NoticeProps) {
  const tone = noticeToneOf(notice.tone);
  return (
    <div
      className={styles.notice}
      data-tone={tone}
      role={tone === "error" ? "alert" : "status"}
    >
      <span className={styles.icon}>
        <Icon name={tone === "neutral" ? "doc" : "alert"} size={18} />
      </span>
      <div>
        {notice.title !== null && (
          <div className={styles.title}>{notice.title}</div>
        )}
        <div className={styles.body}>
          <PageText text={notice.body} />
        </div>
        {notice.link !== null && <NoticeLink link={notice.link} />}
        {children}
      </div>
    </div>
  );
}

function NoticeLink({ link }: { link: PageLink }) {
  const linkToMember = useLinkToMember();
  return (
    <div className={styles.link}>
      <InlineLink href={libraryHref(linkToMember(link.href))}>
        {link.text}
      </InlineLink>
    </div>
  );
}
