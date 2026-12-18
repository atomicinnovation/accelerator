import { act, render } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { stubScrollBox } from "../../../test/stub-scroll-box";
import { DocumentPaneContext } from "./document-pane";
import { useDocumentPanePlace } from "./use-document-pane-place";

interface Block {
  tag: "h2" | "p";
  text: string;
}

interface Shown {
  openMember: string;
  blocks: Block[];
  header?: Block[];
}

const ROW = 20;
const GAP = 20;
const PITCH = ROW + GAP;

function Body({ openMember, blocks, header = [] }: Shown) {
  useDocumentPanePlace(openMember);
  return (
    <article>
      {[...header, ...blocks].map((block, index) =>
        block.tag === "h2" ? (
          // biome-ignore lint/suspicious/noArrayIndexKey: test blocks are positional
          <h2 key={index}>{block.text}</h2>
        ) : (
          // biome-ignore lint/suspicious/noArrayIndexKey: test blocks are positional
          <p key={index}>{block.text}</p>
        ),
      )}
    </article>
  );
}

function Pane(shown: Shown) {
  const [pane, setPane] = useState<HTMLElement | null>(null);
  return (
    <div ref={setPane} data-testid="pane">
      <DocumentPaneContext.Provider value={pane}>
        <Body {...shown} />
      </DocumentPaneContext.Provider>
    </div>
  );
}

const paragraph = (text: string): Block => ({ tag: "p", text });
const heading = (text: string): Block => ({ tag: "h2", text });

function renderPane(initial: Shown) {
  const view = render(<Pane {...initial} />);
  const pane = view.getByTestId("pane");
  stubScrollBox(pane, { height: 200, rowHeight: ROW, rowGap: GAP });
  const scrollTo = (scrollTop: number) => {
    act(() => {
      pane.scrollTop = scrollTop;
      pane.dispatchEvent(new Event("scroll"));
    });
  };
  const show = (shown: Shown) => view.rerender(<Pane {...shown} />);
  const offsetOf = (element: Element) =>
    element.getBoundingClientRect().top - pane.getBoundingClientRect().top;
  return { ...view, pane, scrollTo, show, offsetOf };
}

const LEAD = [paragraph("one"), paragraph("two"), paragraph("three")];

describe("useDocumentPanePlace", () => {
  it("keeps the heading being read at its offset when a paragraph is inserted above it", () => {
    const blocks = [...LEAD, heading("Findings"), paragraph("four")];
    const { scrollTo, show, getByRole, offsetOf } = renderPane({
      openMember: "a/brief.md",
      blocks,
    });
    scrollTo(3 * PITCH - 12);

    show({
      openMember: "a/brief.md",
      blocks: [paragraph("inserted"), ...blocks],
    });

    expect(offsetOf(getByRole("heading", { name: "Findings" }))).toBe(12);
  });

  it("keeps the heading being read at its offset when the header above the body grows", () => {
    const blocks = [...LEAD, heading("Findings"), paragraph("four")];
    const { scrollTo, show, getByRole, offsetOf } = renderPane({
      openMember: "a/brief.md",
      blocks,
    });
    scrollTo(3 * PITCH - 12);

    show({ openMember: "a/brief.md", blocks, header: [paragraph("a mark")] });

    expect(offsetOf(getByRole("heading", { name: "Findings" }))).toBe(12);
  });

  it("restores the recorded occurrence of a repeated heading", () => {
    const blocks = [
      heading("Notes"),
      ...LEAD,
      heading("Notes"),
      paragraph("four"),
    ];
    const { scrollTo, show, getAllByRole, offsetOf } = renderPane({
      openMember: "a/brief.md",
      blocks,
    });
    scrollTo(4 * PITCH - 12);

    show({
      openMember: "a/brief.md",
      blocks: [paragraph("inserted"), ...blocks],
    });

    expect(offsetOf(getAllByRole("heading", { name: "Notes" })[1])).toBe(12);
  });

  it("leaves the pane where it is when no block matches", () => {
    const { pane, scrollTo, show } = renderPane({
      openMember: "a/brief.md",
      blocks: [...LEAD, heading("Findings"), paragraph("four")],
    });
    scrollTo(3 * PITCH - 12);

    show({
      openMember: "a/brief.md",
      blocks: [...LEAD, heading("Results"), paragraph("four")],
    });

    expect(pane.scrollTop).toBe(3 * PITCH - 12);
  });

  it("restores nothing and returns to the top when another member opens", () => {
    const blocks = [...LEAD, heading("Findings"), paragraph("four")];
    const { pane, scrollTo, show } = renderPane({
      openMember: "a/brief.md",
      blocks,
    });
    scrollTo(3 * PITCH - 12);

    show({
      openMember: "b/brief.md",
      blocks: [paragraph("inserted"), ...blocks],
    });

    expect(pane.scrollTop).toBe(0);
  });
});
