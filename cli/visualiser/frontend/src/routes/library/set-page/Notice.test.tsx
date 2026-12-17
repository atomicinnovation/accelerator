import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PageNotice } from "../../../api/types";
import { memberHref, renderInSet } from "../../../test/set-page";
import { Notice } from "./Notice";

function notice(overrides: Partial<PageNotice>): PageNotice {
  return {
    tone: "neutral",
    title: null,
    body: [{ kind: "plain", text: "Body text" }],
    link: null,
    ...overrides,
  };
}

describe("Notice", () => {
  it("announces an error notice as an alert", async () => {
    renderInSet(<Notice notice={notice({ tone: "error" })} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Body text");
  });

  it.each([
    "warn",
    "neutral",
    "unknown",
  ])("announces a %s notice as a status", async (tone) => {
    renderInSet(<Notice notice={notice({ tone })} />);

    expect(await screen.findByRole("status")).toHaveTextContent("Body text");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("is named by its title", async () => {
    renderInSet(<Notice notice={notice({ title: "A title" })} />);

    expect(
      await screen.findByRole("status", { name: "A title" }),
    ).toBeInTheDocument();
  });

  it("draws an unknown tone as neutral", async () => {
    renderInSet(<Notice notice={notice({ tone: "unknown" })} />);

    expect(await screen.findByRole("status")).toHaveAttribute(
      "data-tone",
      "neutral",
    );
  });

  it("renders its title, body and link to a member", async () => {
    renderInSet(
      <Notice
        notice={notice({
          tone: "error",
          title: "Set manifest unreadable",
          body: [
            { kind: "code", text: "manifest.md" },
            { kind: "plain", text: " could not be parsed." },
          ],
          link: { href: "manifest.md", text: "Open manifest.md" },
        })}
      />,
    );

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Set manifest unreadable");
    expect(alert).toHaveTextContent("manifest.md could not be parsed.");
    expect(
      screen.getByRole("link", { name: "Open manifest.md" }),
    ).toHaveAttribute("href", memberHref("manifest.md"));
  });

  it("runs its link on from its body's last sentence", async () => {
    renderInSet(
      <Notice
        notice={notice({
          tone: "error",
          title: "Set manifest unreadable",
          body: [{ kind: "plain", text: "Every member is still listed." }],
          link: { href: "manifest.md", text: "Open manifest.md" },
        })}
      />,
    );

    const link = await screen.findByRole("link", { name: "Open manifest.md" });

    expect(link.parentElement).toHaveTextContent(
      "Every member is still listed. Open manifest.md",
    );
  });

  it("renders no title or link when it has none", async () => {
    renderInSet(<Notice notice={notice({})} />);

    expect(await screen.findByRole("status")).toHaveTextContent(/^Body text$/);
    expect(screen.queryByRole("link")).toBeNull();
  });
});
