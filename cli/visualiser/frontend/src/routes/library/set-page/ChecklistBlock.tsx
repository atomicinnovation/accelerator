import { useId } from "react";
import type {
  PageChecklistBlock,
  PageChecklistGroup,
  PageChecklistItem,
} from "../../../api/types";
import { Icon } from "../../../components/Icon/Icon";
import styles from "./ChecklistBlock.module.css";
import { Mark } from "./Mark";
import { PageText } from "./PageText";

export function ChecklistBlock({ block }: { block: PageChecklistBlock }) {
  return (
    <div className={styles.checklist}>
      {block.summary !== null && (
        <div className={styles.summary}>
          <PageText text={block.summary} />
        </div>
      )}
      {block.groups.map((group, index) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: groups are positional and carry no identity
        <ChecklistGroup key={index} group={group} />
      ))}
    </div>
  );
}

function ChecklistGroup({ group }: { group: PageChecklistGroup }) {
  const headingId = useId();
  const labelledBy = group.heading === null ? undefined : headingId;
  return (
    <section className={styles.group} aria-labelledby={labelledBy}>
      {group.heading !== null && (
        <h2 id={headingId} className={styles.heading}>
          {group.heading}
        </h2>
      )}
      <ul className={styles.items}>
        {group.items.map((item, index) => (
          // biome-ignore lint/suspicious/noArrayIndexKey: items are positional and carry no identity
          <ChecklistItem key={index} item={item} />
        ))}
      </ul>
    </section>
  );
}

function ChecklistItem({ item }: { item: PageChecklistItem }) {
  const textId = useId();
  return (
    <li className={styles.item}>
      <span
        className={styles.tickBox}
        aria-hidden="true"
        data-tick-box
        data-checked={item.checked || undefined}
      >
        {item.checked && <Icon name="check" size={11} />}
      </span>
      <div>
        <div className={styles.text}>
          {item.tag !== null && <span className={styles.tag}>{item.tag}</span>}
          <span id={textId}>
            <PageText text={item.text} />
          </span>
        </div>
        <div className={styles.meta}>
          <span>{item.checked ? "ticked" : "unticked"}</span>
          {item.meta.map((line, index) => (
            // biome-ignore lint/suspicious/noArrayIndexKey: meta lines are positional and carry no identity
            <span key={index}>
              <PageText text={line} />
            </span>
          ))}
        </div>
        {item.chips.length > 0 && (
          <ul className={styles.chips} aria-labelledby={textId}>
            {item.chips.map((chip, index) => (
              // biome-ignore lint/suspicious/noArrayIndexKey: chips are positional and carry no identity
              <li key={index}>
                <Mark mark={chip} shape="tag" />
              </li>
            ))}
          </ul>
        )}
      </div>
    </li>
  );
}
