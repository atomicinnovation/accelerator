import { isLifecycleStage } from "../../../api/status-variant";
import {
  PAGE_NOTICE_TONES,
  PAGE_PIPS,
  type PAGE_REVEALS,
  PAGE_SOURCE_TIER_KINDS,
  PAGE_TOKEN_STYLES,
  type PageEntry,
  type PageGroup,
  type PageRejectedTier,
  type PageSection,
  type PageSourceEntry,
  type PageSourcesBlock,
  type PageSourceTier,
  type PageTieredSource,
} from "../../../api/types";

const NAMED_LOOKS = ["neutral", "quiet", "strong", "accent"] as const;
const TINTED_LOOKS = ["green", "amber", "red"] as const;
const STAGE_TONE = /^stage-(\d+)$/;

export type MarkLook =
  | { look: (typeof NAMED_LOOKS)[number] }
  | { look: (typeof TINTED_LOOKS)[number] }
  | { look: "stage"; stage: number };

export type KnownNoticeTone = (typeof PAGE_NOTICE_TONES)[number];
export type KnownPip = (typeof PAGE_PIPS)[number];
export type KnownTokenStyle = (typeof PAGE_TOKEN_STYLES)[number];
export type KnownReveal = (typeof PAGE_REVEALS)[number];

export type ReadableSpan =
  | { kind: "plain"; text: string }
  | { kind: "code"; text: string }
  | { kind: "link"; href: string; text: string };

export type KnownSourceTier = PageTieredSource | PageRejectedTier;

export type KnownSourceEntry = Omit<PageSourceEntry, "tier"> & {
  tier: KnownSourceTier;
};

export type KnownSourcesBlock = Omit<PageSourcesBlock, "entries"> & {
  entries: KnownSourceEntry[];
};

export type SectionContent =
  | { holds: "groups"; groups: PageGroup[] }
  | { holds: "entries"; entries: PageEntry[] }
  | { holds: "nothing" };

function isOneOf<T extends string>(
  known: readonly T[],
  value: unknown,
): value is T {
  return known.includes(value as T);
}

export function markLookOf(tone: unknown): MarkLook {
  if (isOneOf(NAMED_LOOKS, tone)) return { look: tone };
  if (isOneOf(TINTED_LOOKS, tone)) return { look: tone };
  const stage = Number(
    typeof tone === "string" ? STAGE_TONE.exec(tone)?.[1] : undefined,
  );
  if (isLifecycleStage(stage)) return { look: "stage", stage };
  return { look: "neutral" };
}

export function noticeToneOf(tone: unknown): KnownNoticeTone {
  return isOneOf(PAGE_NOTICE_TONES, tone) ? tone : "neutral";
}

export function pipOf(pip: unknown): KnownPip | null {
  return isOneOf(PAGE_PIPS, pip) ? pip : null;
}

export function tokenStyleOf(style: unknown): KnownTokenStyle | "plain" {
  return isOneOf(PAGE_TOKEN_STYLES, style) ? style : "plain";
}

export function revealOf(reveal: unknown): KnownReveal {
  return reveal === "while-open" ? "while-open" : "always";
}

function readableSpanOf(span: unknown): ReadableSpan | null {
  if (typeof span === "string") return { kind: "plain", text: span };
  if (typeof span !== "object" || span === null) return null;
  const { kind, text, href } = span as Record<string, unknown>;
  if (typeof text !== "string") return null;
  if (kind === "code") return { kind, text };
  if (kind === "link" && typeof href === "string") return { kind, href, text };
  return { kind: "plain", text };
}

export function spansOf(text: unknown): ReadableSpan[] {
  if (!Array.isArray(text)) return [];
  return text.flatMap((span) => readableSpanOf(span) ?? []);
}

function isNonEmptyList<T>(list: T[] | null | undefined): list is T[] {
  return Array.isArray(list) && list.length > 0;
}

export function sectionContentOf(section: PageSection): SectionContent {
  if (isNonEmptyList(section.groups)) {
    return { holds: "groups", groups: section.groups };
  }
  if (isNonEmptyList(section.entries)) {
    return { holds: "entries", entries: section.entries };
  }
  return { holds: "nothing" };
}

export function groupHoldsEntries(group: PageGroup): boolean {
  return isNonEmptyList(group.entries);
}

function isKnownSourceTier(tier: PageSourceTier): tier is KnownSourceTier {
  return isOneOf(PAGE_SOURCE_TIER_KINDS, tier.kind);
}

function isKnownSourceEntry(entry: PageSourceEntry): entry is KnownSourceEntry {
  return isKnownSourceTier(entry.tier);
}

export function knownSourcesBlockOf(
  block: PageSourcesBlock,
): KnownSourcesBlock | null {
  const { entries } = block;
  return entries.every(isKnownSourceEntry) ? { ...block, entries } : null;
}
