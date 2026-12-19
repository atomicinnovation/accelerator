import { describe, expect, it } from "vitest";
import { isWebAddress } from "./types";

describe("isWebAddress", () => {
  it.each([
    "https://a.example/x",
    "HTTP://A.EXAMPLE",
  ])("admits %j", (written) => {
    expect(isWebAddress(written)).toBe(true);
  });

  it.each([
    "javascript:alert(1)",
    "data:text/html,x",
    "mailto:a@b",
    "//a.example",
    "ftp://a.example",
    "https:a.example",
    "",
    " https://a.example",
    "\u0000javascript:x",
    "ht\ttps://a.example",
    "java\tscript:x",
    "https:\\\\a.example",
  ])("refuses %j", (written) => {
    expect(isWebAddress(written)).toBe(false);
  });
});
