import { useContext, useEffect, useLayoutEffect, useRef } from "react";
import { DocumentPaneContext } from "./document-pane";

export type RenderedBody = object | undefined;

interface ReadingPlace {
  openMember: string | null;
  text: string;
  occurrence: number;
  offset: number;
}

interface Shown {
  openMember: string | null;
  renderedBody: RenderedBody;
}

const READING_BLOCKS = "h1, h2, h3, h4, h5, h6, p, li, table";

export function useDocumentPanePlace(
  openMember: string | null,
  renderedBody: RenderedBody,
): void {
  const pane = useContext(DocumentPaneContext);
  const place = useRef<ReadingPlace | null>(null);
  const shown = useRef<Shown>({ openMember, renderedBody });

  useEffect(() => {
    if (pane === null) return;
    const record = () => {
      place.current = readingPlaceIn(pane, shown.current.openMember);
    };
    pane.addEventListener("scroll", record);
    return () => pane.removeEventListener("scroll", record);
  }, [pane]);

  useLayoutEffect(() => {
    const before = shown.current;
    shown.current = { openMember, renderedBody };
    if (pane === null) return;
    if (before.openMember !== openMember) {
      place.current = null;
      pane.scrollTop = 0;
      return;
    }
    const recorded = place.current;
    if (
      recorded?.openMember === openMember &&
      before.renderedBody !== undefined &&
      renderedBody !== undefined &&
      before.renderedBody !== renderedBody
    ) {
      returnTo(pane, recorded);
    }
  }, [pane, openMember, renderedBody]);
}

function readingBlocksIn(pane: HTMLElement): Element[] {
  return [...pane.querySelectorAll(READING_BLOCKS)];
}

function textOf(block: Element): string {
  return block.textContent?.trim() ?? "";
}

function offsetIn(pane: HTMLElement, block: Element): number {
  return block.getBoundingClientRect().top - pane.getBoundingClientRect().top;
}

function readingPlaceIn(
  pane: HTMLElement,
  openMember: string | null,
): ReadingPlace | null {
  const paneTop = pane.getBoundingClientRect().top;
  const blocks = readingBlocksIn(pane);
  const topmost = blocks.find(
    (block) => block.getBoundingClientRect().bottom > paneTop,
  );
  if (topmost === undefined) return null;
  const text = textOf(topmost);
  const occurrence = blocks
    .slice(0, blocks.indexOf(topmost))
    .filter((block) => textOf(block) === text).length;
  return { openMember, text, occurrence, offset: offsetIn(pane, topmost) };
}

function returnTo(pane: HTMLElement, place: ReadingPlace): void {
  const block = readingBlocksIn(pane).filter(
    (candidate) => textOf(candidate) === place.text,
  )[place.occurrence];
  if (block === undefined) return;
  pane.scrollTop += offsetIn(pane, block) - place.offset;
}
