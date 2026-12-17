import { vi } from "vitest";

export interface ScrollBox {
  height: number;
  rowHeight: number;
  rowGap: number;
}

function leavesOf(element: Element): Element[] {
  return [...element.querySelectorAll("*")].filter(
    (descendant) => descendant.children.length === 0,
  );
}

function rect(top: number, height: number): DOMRect {
  return {
    top,
    bottom: top + height,
    height,
    left: 0,
    right: 0,
    width: 0,
    x: 0,
    y: top,
    toJSON: () => ({}),
  };
}

export function stubScrollBox(scroller: HTMLElement, box: ScrollBox): void {
  const pitch = box.rowHeight + box.rowGap;
  const original = Element.prototype.getBoundingClientRect;
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      if (this === scroller) return rect(0, box.height);
      if (!scroller.contains(this)) return original.call(this);
      const leaves = leavesOf(scroller);
      const own = this.children.length === 0 ? [this] : leavesOf(this);
      if (own.length === 0) return rect(0, 0);
      const first = leaves.indexOf(own[0]);
      const last = leaves.indexOf(own[own.length - 1]);
      const top = first * pitch - scroller.scrollTop;
      return rect(top, (last - first) * pitch + box.rowHeight);
    },
  );
}
