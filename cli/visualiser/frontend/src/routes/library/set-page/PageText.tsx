import { libraryHref } from "../../../api/library-document-address";
import { InlineLink } from "../../../components/InlineLink/InlineLink";
import { useIsInsideLink } from "./inside-link";
import styles from "./PageText.module.css";
import { useLinkToMember } from "./set-member-links";
import { type ReadableSpan, spansOf } from "./tolerance";

export function PageText({ text }: { text: unknown }) {
  return spansOf(text).map((span, index) => (
    // biome-ignore lint/suspicious/noArrayIndexKey: spans are positional and carry no identity
    <PageSpan key={index} span={span} />
  ));
}

function PageSpan({ span }: { span: ReadableSpan }) {
  const linkToMember = useLinkToMember();
  const insideLink = useIsInsideLink();
  switch (span.kind) {
    case "plain":
      return span.text;
    case "code":
      return <code className={styles.code}>{span.text}</code>;
    case "link":
      if (insideLink) return span.text;
      return (
        <InlineLink href={libraryHref(linkToMember(span.href))}>
          {span.text}
        </InlineLink>
      );
  }
}
