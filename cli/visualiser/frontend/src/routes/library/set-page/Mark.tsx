import type { ReactNode } from "react";
import { lifecycleStageVariant } from "../../../api/status-variant";
import type { PageMark } from "../../../api/types";
import { Chip } from "../../../components/Chip/Chip";
import { LibraryLinkTo } from "../../../components/LibraryLinkTo/LibraryLinkTo";
import { useIsInsideLink } from "./inside-link";
import styles from "./Mark.module.css";
import { useLinkToMember } from "./set-member-links";
import { type KnownPip, markLookOf, pipOf } from "./tolerance";

export type MarkShape = "pill" | "tag";

interface MarkProps {
  mark: PageMark;
  shape?: MarkShape;
}

export function Mark({ mark, shape = "pill" }: MarkProps) {
  const insideLink = useIsInsideLink();
  const drawn = <DrawnMark mark={mark} shape={shape} />;
  return mark.href === null || insideLink ? (
    drawn
  ) : (
    <MarkLink path={mark.href} shape={shape}>
      {drawn}
    </MarkLink>
  );
}

function DrawnMark({ mark, shape }: Required<MarkProps>) {
  const look = markLookOf(mark.tone);
  const pip = pipOf(mark.pip);
  const split = mark.detail !== null || undefined;
  const label = (
    <>
      <span className={styles.text}>{mark.text}</span>
      {mark.detail !== null && (
        <span className={styles.detail}>{mark.detail}</span>
      )}
    </>
  );
  if (look.look === "stage") {
    return (
      <span className={styles.stage} data-look="stage" data-split={split}>
        <Chip
          variant={lifecycleStageVariant(look.stage)}
          leading={pip && <Pip pip={pip} />}
        >
          {label}
        </Chip>
      </span>
    );
  }
  return (
    <span
      className={styles.mark}
      data-look={look.look}
      data-shape={shape}
      data-split={split}
    >
      {pip && <Pip pip={pip} />}
      {label}
    </span>
  );
}

function Pip({ pip }: { pip: KnownPip }) {
  return <span className={styles.pip} data-pip={pip} aria-hidden="true" />;
}

interface MarkLinkProps {
  path: string;
  shape: MarkShape;
  children: ReactNode;
}

function MarkLink({ path, shape, children }: MarkLinkProps) {
  const linkToMember = useLinkToMember();
  return (
    <LibraryLinkTo
      link={linkToMember(path)}
      className={styles.link}
      data-shape={shape}
    >
      {children}
    </LibraryLinkTo>
  );
}
