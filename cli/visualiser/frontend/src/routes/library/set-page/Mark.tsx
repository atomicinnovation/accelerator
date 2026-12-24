import { type ReactNode, useId, useState } from "react";
import { lifecycleStageVariant } from "../../../api/status-variant";
import type { PageMark } from "../../../api/types";
import { Chip } from "../../../components/Chip/Chip";
import { LibraryLinkTo } from "../../../components/LibraryLinkTo/LibraryLinkTo";
import { useIsInsideLink } from "./inside-link";
import styles from "./Mark.module.css";
import { useLinkToMember } from "./set-member-links";
import { type KnownPip, markLookOf, pipOf } from "./tolerance";

export type MarkShape = "pill" | "tag";
export type DetailShown = "split" | "hover";

interface MarkProps {
  mark: PageMark;
  shape?: MarkShape;
  detailShown?: DetailShown;
}

export function Mark({
  mark,
  shape = "pill",
  detailShown = "split",
}: MarkProps) {
  const insideLink = useIsInsideLink();
  const linked = mark.href !== null && !insideLink;
  const hoverDetail = detailShown === "hover" ? mark.detail : null;
  const face = (describedBy?: string) => {
    const drawn = (
      <MarkFace mark={mark} shape={shape} detailShown={detailShown} />
    );
    return mark.href === null || insideLink ? (
      drawn
    ) : (
      <MarkLink path={mark.href} shape={shape} describedBy={describedBy}>
        {drawn}
      </MarkLink>
    );
  };
  if (hoverDetail === null) return face();
  return (
    <HoverDetail
      detail={hoverDetail}
      tabStop={hoverTabStopOf(linked, insideLink)}
    >
      {face}
    </HoverDetail>
  );
}

type HoverTabStop = "itself" | "its-link" | "none";

function hoverTabStopOf(linked: boolean, insideLink: boolean): HoverTabStop {
  if (linked) return "its-link";
  return insideLink ? "none" : "itself";
}

interface HoverDetailProps {
  detail: string;
  tabStop: HoverTabStop;
  children: (describedBy?: string) => ReactNode;
}

function HoverDetail({ detail, tabStop, children }: HoverDetailProps) {
  const detailId = useId();
  const [dismissed, setDismissed] = useState(false);
  const ownTabStop =
    tabStop === "itself" ? { tabIndex: 0, "aria-describedby": detailId } : {};
  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the handlers only let the tooltip be dismissed, and a mark has no action for a role to name
    <span
      className={styles.hoverShell}
      data-dismissed={dismissed || undefined}
      onKeyDown={(event) => {
        if (event.key === "Escape") setDismissed(true);
      }}
      onBlur={() => setDismissed(false)}
      onMouseLeave={() => setDismissed(false)}
      {...ownTabStop}
    >
      {children(tabStop === "its-link" ? detailId : undefined)}
      <span
        role="tooltip"
        id={detailId}
        className={`srOnly ${styles.hoverDetail}`}
      >
        {detail}
      </span>
    </span>
  );
}

function MarkFace({ mark, shape, detailShown }: Required<MarkProps>) {
  const look = markLookOf(mark.tone);
  const pip = pipOf(mark.pip);
  const splitDetail = detailShown === "split" ? mark.detail : null;
  const split = splitDetail !== null || undefined;
  const label = (
    <>
      <span className={styles.text}>{mark.text}</span>
      {splitDetail !== null && (
        <span className={styles.detail}>{splitDetail}</span>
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
  describedBy?: string;
  children: ReactNode;
}

function MarkLink({ path, shape, describedBy, children }: MarkLinkProps) {
  const linkToMember = useLinkToMember();
  return (
    <LibraryLinkTo
      link={linkToMember(path)}
      className={styles.link}
      data-shape={shape}
      aria-describedby={describedBy}
    >
      {children}
    </LibraryLinkTo>
  );
}
