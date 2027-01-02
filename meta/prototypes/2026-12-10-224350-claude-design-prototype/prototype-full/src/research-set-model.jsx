// Topic-research set model.
//
// Turns a set's raw files (path → text) into the structure the set page
// draws: the manifest and its status, each member's place in the set, the
// outline's rounds, focus areas and pairs, findings and their level notes,
// staleness, and the unrecognised and unmatched groups. Also parses a document's
// `## Sources` section. Pure functions; no React.

(function () {
  const SET_STATUSES = ["briefed", "outlined", "researching", "synthesised", "complete"];
  const MEMBER_KINDS = ["brief", "outline", "finding", "level-note", "synthesis", "report"];
  const PROFILES = ["web", "openalex", "arxiv"];

  const KIND_DIRECTORIES = {
    "brief": null, "outline": null, "synthesis": null,
    "finding": "findings", "level-note": "findings", "report": "reports",
  };
  const LEVEL_NOTE_RE = /^findings\/([^/]+)\.levels\/([^/]+)\.md$/;
  const isFindingPath = (p) => /^findings\/\d+-[^/]*\.md$/.test(p);
  const isLineage = (text) => {
    const segments = text.split("-");
    return segments.every((s) => /^[1-9]\d*$/.test(s)) && Number(segments[0]) === segments.length;
  };
  const levelNoteParts = (p) => {
    const m = p.match(LEVEL_NOTE_RE);
    return m && isLineage(m[2]) ? { findingPath: `findings/${m[1]}.md`, lineage: m[2] } : null;
  };
  const KIND_NAMES = {
    "brief":      (p) => p === "brief.md",
    "outline":    (p) => p === "outline.md",
    "synthesis":  (p) => p === "synthesis.md",
    "finding":    isFindingPath,
    "level-note": (p) => levelNoteParts(p) != null,
    "report":     (p) => /^reports\/[^/.][^/]*\.md$/.test(p),
  };

  // ── Frontmatter ─────────────────────────────────────────────────────────
  // A small YAML subset: `key: value` lines, values quoted strings, numbers,
  // booleans, null, or inline JSON-style arrays. Anything else is malformed.
  function parseValue(raw) {
    const v = raw.trim();
    if (v === "") return { ok: true, value: "" };
    if (v.startsWith('"') || v.startsWith("[")) {
      try { return { ok: true, value: JSON.parse(v) }; } catch (e) { return { ok: false }; }
    }
    if (/^-?\d+(\.\d+)?$/.test(v)) return { ok: true, value: Number(v) };
    if (v === "true" || v === "false") return { ok: true, value: v === "true" };
    if (v === "null" || v === "~") return { ok: true, value: null };
    if (/^[^"'\[\]{}#]+$/.test(v)) return { ok: true, value: v };
    return { ok: false };
  }

  // → { fmState: "ok" | "absent" | "malformed", fm, body, raw }
  function parseDoc(text) {
    const raw = text;
    const lines = text.split("\n");
    if (lines[0].trim() !== "---") return { fmState: "absent", fm: null, body: text, raw };
    let end = -1;
    for (let i = 1; i < lines.length; i++) { if (lines[i].trim() === "---") { end = i; break; } }
    if (end < 0) return { fmState: "malformed", fm: null, body: null, raw };
    const fm = {};
    for (let i = 1; i < end; i++) {
      const l = lines[i];
      if (l.trim() === "" || l.trim().startsWith("#")) continue;
      const m = l.match(/^([A-Za-z_][\w-]*):(.*)$/);
      if (!m) return { fmState: "malformed", fm: null, body: null, raw };
      const pv = parseValue(m[2]);
      if (!pv.ok) return { fmState: "malformed", fm: null, body: null, raw };
      fm[m[1]] = pv.value;
    }
    return { fmState: "ok", fm, body: lines.slice(end + 1).join("\n").replace(/^\n+/, ""), raw };
  }

  // ── Lineage ordering ─────────────────────────────────────────────────────
  // A lineage is the level, then the position under each ancestor (2-1, 3-1-1).
  // Comparing segment by segment as numbers orders level first, then position:
  // every level-2 note before every level-3 note.
  function compareLineage(a, b) {
    const x = a.split("-").map(Number), y = b.split("-").map(Number);
    for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return x[i] - y[i];
    return x.length - y.length;
  }

  // ── Outline ─────────────────────────────────────────────────────────────
  const ITEM_RE = /^\s*-\s+\[( |x|X)\]\s+(.*?)(?:\s+—\s+profiles:\s*(.*?))?\s*$/;
  function parseOutline(body) {
    const rounds = [];
    let cur = null;
    for (const l of (body || "").split("\n")) {
      const h = l.match(/^##\s+Round\s+(\d+)\s*$/);
      if (h) { cur = { n: Number(h[1]), items: [] }; rounds.push(cur); continue; }
      if (/^#{1,2}\s/.test(l)) { cur = null; continue; }
      if (!cur) continue;
      const m = l.match(ITEM_RE);
      if (!m) continue;
      const profiles = m[3] ? m[3].split(",").map((s) => s.trim()).filter(Boolean) : ["web"];
      cur.items.push({ question: m[2].trim(), ticked: m[1] !== " ", profiles, round: cur.n });
    }
    return rounds;
  }

  // Split an outline body into the text before the rounds, the rounds, and
  // the text after (so the outline view can replace only the rounds).
  function splitOutlineBody(body) {
    const lines = (body || "").split("\n");
    const first = lines.findIndex((l) => /^##\s+Round\s+\d+\s*$/.test(l));
    if (first < 0) return { before: body || "", after: "", hasRounds: false };
    let last = lines.length;
    for (let i = first + 1; i < lines.length; i++) {
      if (/^#{1,2}\s/.test(lines[i]) && !/^##\s+Round\s+\d+\s*$/.test(lines[i])) { last = i; break; }
    }
    return { before: lines.slice(0, first).join("\n"), after: lines.slice(last).join("\n"), hasRounds: true };
  }

  // ── Sources ─────────────────────────────────────────────────────────────
  const TIER_RE = /^tier-[123]$/;
  function parseTier(text) {
    const m = text.match(/^(tier-[123])(?:\s+\((.*)\))?$/);
    if (!m) return null;
    const out = { base: m[1], retracted: false, withdrawn: false, also: [] };
    if (m[2] == null) return out;
    const parts = m[2].split("; ");
    const order = ["retracted", "withdrawn", "also"];
    let pos = 0;
    for (const p of parts) {
      let kind;
      if (p === "retracted") kind = "retracted";
      else if (p === "withdrawn") kind = "withdrawn";
      else if (/^also\s/.test(p)) kind = "also";
      else return null;
      const at = order.indexOf(kind);
      if (at < pos) return null;
      pos = at + 1;
      if (kind === "also") {
        const tiers = p.slice(5).split(",").map((s) => s.trim());
        if (!tiers.length || !tiers.every((t) => TIER_RE.test(t))) return null;
        out.also = tiers;
      } else out[kind] = true;
    }
    return out;
  }

  const ENTRY_RE = /^-\s+\[(.+?)\]\((\S+?)\)(.*)$/;
  const META_RE = /^ {2,}-\s+([^:\s][^:]*):\s?(.*)$/;

  // → { state: "absent" } |
  //   { state: "declared-empty" | "present", entries, unread, before, after }
  function parseSources(body) {
    const lines = (body || "").split("\n");
    const start = lines.findIndex((l) => /^##\s+Sources\s*$/.test(l));
    if (start < 0) return { state: "absent", before: body || "", after: "" };
    let end = lines.length;
    for (let i = start + 1; i < lines.length; i++) if (/^#{1,2}\s/.test(lines[i])) { end = i; break; }
    const entries = [], unread = [];
    let declared = false, last = null;
    for (const l of lines.slice(start + 1, end)) {
      if (l.trim() === "") continue;
      if (l.trim() === "None found.") { declared = true; last = null; continue; }
      const e = l.match(ENTRY_RE);
      if (e) {
        const segs = e[3].split(" — ");
        const tierText = (segs[1] || "").trim();
        const venue = segs.slice(2).join(" — ").trim();
        const tier = parseTier(tierText);
        last = { title: e[1], url: e[2], tierText, tier, venue: venue || null, meta: [] };
        entries.push(last);
        continue;
      }
      const m = l.match(META_RE);
      if (m && last) { last.meta.push({ key: m[1].trim(), value: m[2] }); continue; }
      unread.push(l);
      last = null;
    }
    return {
      state: declared && entries.length === 0 ? "declared-empty" : "present",
      entries, unread,
      before: lines.slice(0, start).join("\n"),
      after: lines.slice(end).join("\n"),
    };
  }

  // ── Set model ───────────────────────────────────────────────────────────
  const filename = (p) => p.split("/").pop();
  const directoryOf = (p) => (p.includes("/") ? p.slice(0, p.lastIndexOf("/")) : null);
  const byPath = (a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : 0);
  const inKindDirectory = (kind, p) => {
    const directory = KIND_DIRECTORIES[kind];
    return directory === null ? !p.includes("/") : p.startsWith(directory + "/");
  };

  function recogniseMember(path, parsed) {
    if (parsed.fmState === "malformed") return { kind: null, reason: { code: "unparseable" } };
    const kind = parsed.fm ? parsed.fm.kind : undefined;
    if (kind == null || kind === "") return { kind: null, reason: { code: "no-kind" } };
    if (!MEMBER_KINDS.includes(kind)) return { kind, reason: { code: "not-member-kind", kind } };
    if (!inKindDirectory(kind, path)) return { kind, reason: { code: "misplaced", kind, directory: directoryOf(path) } };
    if (!KIND_NAMES[kind](path)) return { kind, reason: { code: "misnamed", kind } };
    return { kind, reason: null };
  }

  function orphanLevelNotes(members) {
    const findingPaths = new Set(members.filter((d) => !d.unrecognised && d.kind === "finding").map((d) => d.path));
    for (const d of members) {
      if (d.unrecognised || d.kind !== "level-note") continue;
      const { findingPath } = levelNoteParts(d.path);
      if (!findingPaths.has(findingPath)) d.unrecognised = { code: "orphaned", findingPath };
    }
  }

  function documentStanding(members, document) {
    const exactName = `${document}.md`;
    const present = members
      .filter((d) => d.path.toLowerCase() === exactName && d.path.slice(0, -3) === document)
      .sort(byPath);
    if (!present.length) return null;
    const recognised = present.find((d) => !d.unrecognised && d.kind === document);
    if (recognised) return { standing: "recognised", path: recognised.path, doc: recognised };
    const named = present[0];
    return {
      standing: "unrecognised", path: named.path, reason: named.unrecognised,
      exactNameTaken: named.path !== exactName && present.some((d) => d.path === exactName),
    };
  }

  function buildSet(setId, files, unreadablePaths = []) {
    const docs = {};
    for (const [path, text] of Object.entries(files || {})) {
      const parsed = parseDoc(text);
      const isRoot = path === "manifest.md";
      const recognition = isRoot ? { kind: "manifest", reason: null } : recogniseMember(path, parsed);
      const fm = parsed.fm || {};
      docs[path] = {
        path, isRoot, ...parsed,
        readable: !unreadablePaths.includes(path),
        kind: recognition.kind,
        unrecognised: recognition.reason,
        title: parsed.fmState === "ok" && fm.title ? fm.title : filename(path),
      };
    }

    // Manifest and set-level error.
    const man = docs["manifest.md"] || null;
    if (!man) return null;
    let error = null;
    if (man.fmState !== "ok") error = { code: "unparseable", recordedStatus: null };
    else if (!SET_STATUSES.includes(man.fm.status)) {
      error = { code: "bad-status", recordedStatus: man.fm.status != null ? String(man.fm.status) : null };
    }
    const mfm = !error ? man.fm : {};
    const status = error ? null : mfm.status;
    const roundCount = error ? null : Number(mfm.round_count) || 0;
    const primary = error ? null : mfm.primary || null;
    const reopened = !error && status === "researching" && primary === "synthesis.md";
    const title = !error && mfm.title ? mfm.title : setId;

    const members = Object.values(docs).filter((d) => !d.isRoot);
    orphanLevelNotes(members);
    const recognisedOf = (k) => members.filter((d) => !d.unrecognised && d.kind === k);
    const brief = documentStanding(members, "brief");
    const outlineStanding = documentStanding(members, "outline");
    const synthDoc = recognisedOf("synthesis")[0] || null;
    const briefDoc = brief && brief.standing === "recognised" ? brief.doc : null;
    const allowed = briefDoc && Array.isArray(briefDoc.fm.source_profiles) ? briefDoc.fm.source_profiles : ["web"];

    // Findings and their level notes.
    const findings = recognisedOf("finding").map((d) => ({
      doc: d, path: d.path,
      question: String(d.fm.question || "").trim(),
      profile: d.fm.source_profile || "web",
      round: d.fm.round != null ? Number(d.fm.round) : null,
      depth: d.fm.depth != null ? Number(d.fm.depth) : 1,
      levels: [],
    })).sort((a, b) => a.path.localeCompare(b.path));
    const byFindingPath = Object.fromEntries(findings.map((f) => [f.path, f]));
    for (const d of recognisedOf("level-note")) {
      const { findingPath, lineage } = levelNoteParts(d.path);
      byFindingPath[findingPath].levels.push({
        doc: d, path: d.path, lineage,
        // The first lineage segment is the level; the rest are positions.
        level: d.fm.level != null ? Number(d.fm.level) : Number(lineage.split("-")[0]),
        title: d.title,
        followUps: Array.isArray(d.fm.follow_ups) ? d.fm.follow_ups : [],
      });
    }
    findings.forEach((f) => f.levels.sort((a, b) => compareLineage(a.lineage, b.lineage)));

    // Outline, focus areas and pairs.
    const outlineReadable = !!outlineStanding && outlineStanding.standing === "recognised" && outlineStanding.doc.readable;
    const rounds = outlineReadable ? parseOutline(outlineStanding.doc.body) : [];
    const outline = outlineStanding && outlineStanding.standing === "recognised"
      ? { ...outlineStanding, readable: outlineReadable, rounds }
      : outlineStanding;
    const focusAreas = [];
    const faByQ = {};
    for (const r of rounds) for (const it of r.items) {
      let fa = faByQ[it.question];
      if (!fa) {
        fa = { id: "Q" + (focusAreas.length + 1), question: it.question, items: [], findings: [], rounds: [] };
        faByQ[it.question] = fa; focusAreas.push(fa);
      }
      fa.items.push(it);
      if (!fa.rounds.includes(r.n)) fa.rounds.push(r.n);
      it.focusArea = fa;
    }
    const unmatched = [];
    for (const f of findings) {
      const fa = faByQ[f.question];
      if (fa) { fa.findings.push(f); f.focusArea = fa; } else unmatched.push(f);
    }
    for (const fa of focusAreas) {
      const assigned = new Set(fa.items.flatMap((it) => it.profiles));
      fa.findings.forEach((f) => { f.unassigned = !assigned.has(f.profile); });
      fa.findings.sort((a, b) => (a.round || 0) - (b.round || 0) || PROFILES.indexOf(a.profile) - PROFILES.indexOf(b.profile));
    }
    for (const r of rounds) for (const it of r.items) {
      it.pairs = it.profiles.map((p) => {
        const f = it.focusArea.findings.find((x) => x.profile === p);
        if (f) return { profile: p, state: "researched", finding: f };
        if (!allowed.includes(p)) return { profile: p, state: "skipped" };
        return { profile: p, state: "outstanding" };
      });
    }

    // Synthesis and reports, with staleness.
    let synthesis = null;
    if (synthDoc) {
      const rc = Number(synthDoc.fm.rounds_covered);
      const behind = !error && rc < roundCount;
      synthesis = {
        doc: synthDoc, path: synthDoc.path, roundsCovered: rc,
        stale: !error && (behind || reopened),
        staleBecause: behind ? "rounds" : reopened ? "reopened" : null,
      };
    }
    const reports = recognisedOf("report").map((d) => {
      const rc = Number(d.fm.rounds_covered);
      return {
        doc: d, path: d.path, question: d.fm.question || d.title,
        coverage: d.fm.coverage, roundsCovered: rc,
        stale: !error && rc < roundCount,
        reopened,
      };
    }).sort((a, b) => a.path.localeCompare(b.path));

    const unrecognisedMembers = members.filter((d) => d.unrecognised).sort((a, b) => a.path.localeCompare(b.path));

    return {
      id: setId, title, docs, error, status, roundCount, primary, reopened,
      manifest: man, brief, outline,
      focusAreas, findings, unmatched, synthesis, reports, unrecognisedMembers, allowedProfiles: allowed,
    };
  }

  // The member a set URL shows: primary, then brief.md, then the manifest.
  // Under a set-level error: the brief, or nothing.
  function defaultMemberPath(set) {
    if (set.error) return set.docs["brief.md"] ? "brief.md" : null;
    if (set.primary && set.docs[set.primary]) return set.primary;
    if (set.docs["brief.md"]) return "brief.md";
    return "manifest.md";
  }

  function findingOf(set, path) {
    for (const f of set.findings) {
      if (f.path === path) return f;
      if (f.levels.some((l) => l.path === path)) return f;
    }
    return null;
  }

  Object.assign(window, {
    RSET: {
      SET_STATUSES, MEMBER_KINDS, PROFILES,
      parseDoc, parseOutline, splitOutlineBody, parseSources, parseTier,
      compareLineage, buildSet, defaultMemberPath, findingOf,
    },
  });
})();
