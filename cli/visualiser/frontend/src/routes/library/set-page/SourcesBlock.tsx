import { useId } from "react";
import {
  isWebAddress,
  type PageRejectedTier,
  type PageSourceMetadataPair,
  type PageTieredSource,
  type PageUnreadLines,
} from "../../../api/types";
import { Icon } from "../../../components/Icon/Icon";
import { InlineLink } from "../../../components/InlineLink/InlineLink";
import { Mark } from "./Mark";
import styles from "./SourcesBlock.module.css";
import type {
  KnownSourceEntry,
  KnownSourcesBlock,
  KnownSourceTier,
} from "./tolerance";

export function SourcesBlock({ block }: { block: KnownSourcesBlock }) {
  const headingId = useId();
  return (
    <section className={styles.sources} aria-labelledby={headingId}>
      <h2 id={headingId} className={styles.heading}>
        {block.heading}
      </h2>
      {block.entries.length > 0 && (
        <ul className={styles.entries}>
          {block.entries.map((entry, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: a source may be listed twice, so entries carry no identity
            <SourceEntry key={index} entry={entry} />
          ))}
        </ul>
      )}
      {block.emptyState !== null && (
        <p className={styles.emptyState}>{block.emptyState}</p>
      )}
      {block.unread !== null && <UnreadLinesNotice unread={block.unread} />}
    </section>
  );
}

function SourceEntry({ entry }: { entry: KnownSourceEntry }) {
  return (
    <li className={styles.entry}>
      <SourceTitle title={entry.title} url={entry.url} />
      <div className={styles.line}>
        <SourceTier tier={entry.tier} />
        {entry.venue !== null && (
          <span className={styles.venue}>{entry.venue}</span>
        )}
      </div>
      {entry.metadata.length > 0 && (
        <SourceMetadata metadata={entry.metadata} />
      )}
    </li>
  );
}

function SourceTitle({ title, url }: { title: string; url: string | null }) {
  return (
    <span className={styles.title}>
      {url !== null && isWebAddress(url) ? (
        <InlineLink href={url} target="_blank" rel="noopener noreferrer">
          {title}
        </InlineLink>
      ) : (
        title
      )}
    </span>
  );
}

function SourceTier({ tier }: { tier: KnownSourceTier }) {
  switch (tier.kind) {
    case "tiered":
      return <SourceTierMarks tier={tier} />;
    case "rejected":
      return <RejectedTier tier={tier} />;
  }
}

function SourceTierMarks({ tier }: { tier: PageTieredSource }) {
  return (
    <>
      <Mark mark={tier.base} shape="tag" detailShown="hover" />
      {tier.base.detail !== null && (
        <span className="srOnly">{tier.base.detail}</span>
      )}
      {tier.retracted !== null && <Mark mark={tier.retracted} shape="tag" />}
      {tier.withdrawn !== null && <Mark mark={tier.withdrawn} shape="tag" />}
      {tier.also.map((also, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: also tiers are positional and carry no identity
        <Mark key={index} mark={also} shape="tag" />
      ))}
    </>
  );
}

function RejectedTier({ tier }: { tier: PageRejectedTier }) {
  return (
    <span className={styles.rejectedTier}>
      <span className={styles.rejectedLabel}>{tier.label}</span>
      <span className={styles.rejectedText}>{tier.text}</span>
    </span>
  );
}

function SourceMetadata({ metadata }: { metadata: PageSourceMetadataPair[] }) {
  return (
    <dl className={styles.metadata}>
      {metadata.map((pair, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: metadata pairs are positional and carry no identity
        <div key={index} className={styles.metadataPair}>
          <dt>{pair.key}</dt>
          <dd>{pair.value}</dd>
        </div>
      ))}
    </dl>
  );
}

function UnreadLinesNotice({ unread }: { unread: PageUnreadLines }) {
  return (
    <details className={styles.unread}>
      <summary>
        <Icon name="chevron-right" size={12} className={styles.chevron} />
        <span>{unread.summary}</span>
      </summary>
      <pre className={styles.unreadLines}>
        {unread.lines.map((line, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: lines are positional and carry no identity
          <span key={index}>
            {line}
            {"\n"}
          </span>
        ))}
      </pre>
    </details>
  );
}
