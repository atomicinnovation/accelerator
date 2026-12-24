import type { Locator, Page } from "@playwright/test";

export interface LinkLook {
  textDecorationLine: string;
  backgroundColor: string;
}

export function lookOf(link: Locator): Promise<LinkLook> {
  return link.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      textDecorationLine: style.textDecorationLine,
      backgroundColor: style.backgroundColor,
    };
  });
}

export function accentFaint(page: Page): Promise<string> {
  return page.evaluate(() => {
    const probe = document.createElement("span");
    probe.style.background = "var(--ac-accent-faint)";
    document.body.append(probe);
    const colour = getComputedStyle(probe).backgroundColor;
    probe.remove();
    return colour;
  });
}
