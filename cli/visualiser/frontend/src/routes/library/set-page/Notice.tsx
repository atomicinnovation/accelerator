import { type ReactNode, useId } from "react";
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
  const titleId = useId();
  const labelledBy = notice.title === null ? undefined : titleId;
  const content = (
    <>
      <span className={styles.icon}>
        <Icon name={tone === "neutral" ? "doc" : "alert"} size={18} />
      </span>
      <div>
        {notice.title !== null && (
          <div id={titleId} className={styles.title}>
            {notice.title}
          </div>
        )}
        <div className={styles.body}>
          <PageText text={notice.body} />
          {notice.link !== null && (
            <>
              {" "}
              <NoticeLink link={notice.link} />
            </>
          )}
        </div>
        {children}
      </div>
    </>
  );
  return tone === "error" ? (
    <div
      className={styles.notice}
      data-tone={tone}
      role="alert"
      aria-labelledby={labelledBy}
    >
      {content}
    </div>
  ) : (
    <div
      className={styles.notice}
      data-tone={tone}
      role="status"
      aria-labelledby={labelledBy}
    >
      {content}
    </div>
  );
}

function NoticeLink({ link }: { link: PageLink }) {
  const linkToMember = useLinkToMember();
  return (
    <InlineLink href={libraryHref(linkToMember(link.href))}>
      {link.text}
    </InlineLink>
  );
}
