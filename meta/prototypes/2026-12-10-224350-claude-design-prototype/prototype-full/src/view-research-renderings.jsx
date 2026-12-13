// Fixed renderings of the topic-research set page, for the implementation
// stories to cite by number.
//
//   #/design/topic-research        index of the fourteen renderings + labels
//   #/design/topic-research/<n>    one rendering: the full app frozen in one
//                                  state, with the tab title carrying n + name
//
// Links inside a rendering are the set page's real member URLs; where the
// rendering uses a fixture variant, they carry ?state=<variant> so clicking
// through stays in that set's state.

const LAP_ID = "llm-agent-planning";
const LAP_F01_WEB = "findings/01-how-do-llm-agents-decompose-and-plan-multi-step-tasks-web.md";
const LAP_F03_WEB = "findings/03-how-do-agents-recover-from-failed-steps-web.md";
const LAP_F06_WEB = "findings/06-which-hardware-trains-agent-models-fastest-web.md";

const RESEARCH_RENDERINGS = [
  { n: "1", name: "Briefed set", setId: "sse-vs-websocket-transports", member: null,
    shows: "A briefed set open on its brief, with the empty state for the outline, the findings, the synthesis and the reports." },
  { n: "2", name: "Outlined set", setId: "prompt-caching-economics", member: "outline.md",
    shows: "The outline by round: each item unticked, every profile outstanding, and no findings." },
  { n: "3", name: "Researching set, mid-round", setId: "agentic-eval-harnesses", member: "outline.md",
    shows: "Ticked and unticked items; researched, outstanding and skipped pairs; each finding's depth; an openalex finding for Q2 that no outline item assigns; Q2 asked in rounds 1 and 2." },
  { n: "4", name: "Synthesised set", group: true },
  { n: "4a", name: "Synthesis open", parent: "4", setId: LAP_ID, member: null,
    shows: "The synthesis open from the set URL. Reports under their questions with coverage: two answered (one stale), one partial." },
  { n: "4b", name: "Partial report open", parent: "4", setId: LAP_ID, member: "reports/which-gpus-train-agent-models-fastest.md",
    shows: "The same set with the partial report open, its Gaps section rendered within it." },
  { n: "4c", name: "Complete set", parent: "4", setId: LAP_ID, state: "4c", member: null,
    shows: "4a with status complete; nothing else differs." },
  { n: "5", name: "Reopened set", setId: LAP_ID, state: "5", member: null,
    shows: "Researching with the reopened mark beside it; the synthesis stale; every report marked may be out of date; one report also stale." },
  { n: "6", name: "Finding with level notes and tiered sources", group: true },
  { n: "6a", name: "Finding with level notes", parent: "6", setId: LAP_ID, member: LAP_F01_WEB,
    shows: "A depth-3 finding with its level notes 1, 2-1, 2-2, 3-1-1, level first then position, each with its question, level and follow-ups. Sources: all three tiers, retracted, withdrawn, an also suffix of two tiers, two metadata keys, no venue, a rejected tier-4, and the collapsed notice for two unread lines." },
  { n: "6b", name: "None found", parent: "6", setId: LAP_ID, member: LAP_F06_WEB,
    shows: "A finding whose Sources section is declared empty, showing No sources found." },
  { n: "6c", name: "Unread lines expanded", parent: "6", setId: LAP_ID, member: LAP_F01_WEB, frozen: { sourcesOpen: true },
    shows: "6a with the unread-lines notice expanded." },
  { n: "7", name: "Unrecognised and unmatched", setId: LAP_ID, state: "7", member: "findings/notes.md",
    shows: "The unrecognised group with one member for each of the six unrecognised reasons, one finding in the unmatched group, and the malformed findings/notes.md open under its filename with its reason." },
  { n: "8", name: "Removed document", group: true },
  { n: "8a", name: "Document removed", parent: "8", setId: LAP_ID, state: "8a", member: LAP_F03_WEB,
    frozen: { removedPath: LAP_F03_WEB }, toastPath: LAP_F03_WEB,
    shows: "The open finding was deleted from disk: the removed state with its link back to the set, and the deletion toast." },
  { n: "8b", name: "Member not found", parent: "8", setId: LAP_ID, member: "findings/07-how-do-agents-share-plans-across-sessions-web.md",
    shows: "A member URL that names no document: the not-found state." },
  { n: "9", name: "Set-level error", setId: LAP_ID, state: "9", member: null,
    shows: "An unclosed manifest frontmatter: the error naming manifest.md, every member still listed, the brief open, and no status." },
];

function researchRendering(n) {
  return RESEARCH_RENDERINGS.find((r) => r.n === n && !r.group) || null;
}

// The library route a rendering stands in for — drives the top bar and the
// global sidebar's active state.
function researchRenderingRoute(r) {
  return { view: "library", type: "topic-research", docId: r.setId, member: r.member, state: r.state || null, slug: null };
}

function researchRenderingToast(r) {
  if (!r || !r.toastPath) return null;
  return {
    id: "frozen-" + r.n, kind: "warn", ttl: 0,
    title: RSET_LABELS.removedToastTitle,
    body: <><code>{r.toastPath}</code>{RSET_LABELS.removedToastBody(r.toastPath).slice(r.toastPath.length)}</>,
  };
}

function ResearchRendering({ n }) {
  const r = researchRendering(n);
  if (!r) {
    return (
      <div className="ac-page">
        <div className="ac-empty">
          <div className="ac-empty__title">No rendering {n}</div>
          <div className="ac-empty__body"><a className="ac-link" href="#/design/topic-research">All topic-research renderings</a></div>
        </div>
      </div>
    );
  }
  return <ResearchSetPage key={r.n} setId={r.setId} member={r.member} state={r.state || null} frozen={r.frozen || null}/>;
}

// ── Label table ────────────────────────────────────────────────────────────
function researchLabelRows() {
  const L = RSET_LABELS;
  const memberKinds = window.RSET.MEMBER_KINDS;
  const fixed = [
    ["Reopened mark on a report", L.reportReopened, "5"],
    ["Unread-lines notice (2 lines)", L.unread(2), "6a, 6c"],
    ["Unread-lines notice (1 line)", L.unread(1), "—"],
    ["Rejected tier", L.rejectedTier, "6a"],
    ["Sources empty state", L.sourcesEmpty, "6b"],
    ["Tier elements", "tier-1, tier-2, tier-3", "6a"],
    ["Source marks", "retracted, withdrawn, also tier-N", "6a"],
    ["Coverage", `${L.coverage.answered}, ${L.coverage.partial}`, "4a, 4b, 5"],
    ["Pair states", `${L.pair.researched}, ${L.pair.outstanding}, ${L.pair.skipped}`, "2, 3"],
    ["Statuses", "Briefed, Outlined, Researching, Synthesised, Complete", "1, 2, 3, 4a, 4c"],
  ];
  const mine = [
    ["Reopened mark beside the status", L.reopened, "5"],
    ["Stale mark", L.stale, "4a, 5"],
    ["Stale detail: behind round_count", L.staleRounds("N", "M") + "  (e.g. " + L.staleRounds(2, 3) + ")", "4a, 5"],
    ["Stale detail: set reopened", L.staleReopened, "5"],
    ["Unrecognised group heading", L.unrecognisedGroup, "7"],
    ["Unrecognised mark on the open document", L.unrecognisedMark, "7"],
    ["Unrecognised reason: unparseable frontmatter", L.reasons["unparseable"]({ code: "unparseable" }), "7"],
    ["Unrecognised reason: not a member kind", L.reasons["not-member-kind"]({ code: "not-member-kind", kind: "<kind>" }) + "  (e.g. " + L.reasons["not-member-kind"]({ code: "not-member-kind", kind: "manifest" }) + ")", "7"],
    ["Unrecognised reason: no kind", L.reasons["no-kind"]({ code: "no-kind" }), "7"],
    ["Unrecognised reason: misplaced", L.reasons["misplaced"]({ code: "misplaced", kind: "finding", directory: "reports" }), "7"],
    ["Unrecognised reason: misnamed", L.reasons["misnamed"]({ code: "misnamed", kind: "report" }), "7"],
    ["Unrecognised reason: orphaned", L.reasons["orphaned"]({ code: "orphaned", findingPath: "<finding path>" }) + "  (e.g. " + L.reasons["orphaned"]({ code: "orphaned", findingPath: "findings/09-gone-web.md" }) + ")", "7"],
    ["Unrecognised reason: unknown code", L.reason({ code: "<code>" }), "—"],
    ["Kind phrase", memberKinds.map(L.kindPhrase).join(", "), "7"],
    ["Kind phrase: unknown kind", L.kindPhrase("<kind>"), "—"],
    ["Expected directory, for misplaced", memberKinds.map((k) => `${k}: ${L.expectedDirectory(k)}`).join("; "), "7"],
    ["Expected directory: unknown kind", L.expectedDirectory("<kind>"), "—"],
    ["Expected name, for misnamed", memberKinds.map((k) => `${k}: ${L.expectedName(k)}`).join("; "), "7"],
    ["Expected name: unknown kind", L.expectedName("<kind>"), "—"],
    ["Brief or outline remedy: unparseable", L.documentRemedies["unparseable"]({ code: "unparseable" }, "<document>", false), "—"],
    ["Brief or outline remedy: no kind", L.documentRemedies["no-kind"]({ code: "no-kind" }, "<document>", false), "—"],
    ["Brief or outline remedy: not a member kind", L.documentRemedies["not-member-kind"]({ code: "not-member-kind", kind: "<kind>" }, "<document>", false), "—"],
    ["Brief or outline remedy: misplaced", L.documentRemedies["misplaced"]({ code: "misplaced", kind: "<kind>", directory: null }, "<document>", false), "—"],
    ["Brief or outline remedy: misnamed, another kind", L.documentRemedies["misnamed"]({ code: "misnamed", kind: "<kind>" }, "<document>", false), "—"],
    ["Brief or outline remedy: misnamed, exact name free", L.documentRemedies["misnamed"]({ code: "misnamed", kind: "outline" }, "outline", false), "—"],
    ["Brief or outline remedy: misnamed, exact name taken", L.documentRemedies["misnamed"]({ code: "misnamed", kind: "outline" }, "outline", true), "—"],
    ["Brief or outline remedy: unknown code", L.documentRemedy({ reason: { code: "<code>" }, exactNameTaken: false }, "<document>"), "—"],
    ["Brief not recognised", L.briefUnrecognised("<path>", "<remedy>") + "  (e.g. " + L.briefUnrecognised("brief.md", L.documentRemedies["misplaced"]({ code: "misplaced", kind: "report", directory: null }, "brief", false)) + ")", "—"],
    ["Outline not readable", L.empty.outlineUnreadable("<path>") + "  (e.g. " + L.empty.outlineUnreadable("outline.md") + ")", "—"],
    ["Outline not recognised", L.empty.outlineUnrecognised("<path>", "<remedy>") + "  (e.g. " + L.empty.outlineUnrecognised("outline.md", L.documentRemedies["no-kind"]({ code: "no-kind" }, "outline", false)) + ")", "—"],
    ["Unmatched group heading", L.unmatchedGroup, "7"],
    ["Unmatched group note", L.unmatchedNote, "7"],
    ["Finding for an unassigned profile", L.unassigned, "3"],
    ["Finding depth", L.depth("N"), "3, 4a"],
    ["Finding round", L.round("N"), "3, 4a"],
    ["Focus area with no findings yet", L.focusNoFindings, "5"],
    ["Level note level", L.level("N"), "6a"],
    ["Level note follow-ups heading", L.followUps, "6a"],
    ["Level note with no follow-ups", L.noFollowUps, "6a"],
    ["Outline item checkbox", `${L.ticked}, ${L.unticked}`, "2, 3"],
    ["Question asked in another round", L.alsoAsked(["N"]) + "  (e.g. " + L.alsoAsked([2]) + ")", "3"],
    ["Outline summary", L.outlineSummary(2, 4, 5, 9), "2, 3"],
    ["Empty state: no outline", `${L.empty.outline.title} — ${L.empty.outline.body}`, "1"],
    ["Empty state: no findings", `${L.empty.findings.title} — ${L.empty.findings.body}`, "1, 2"],
    ["Empty state: no synthesis", `${L.empty.synthesis.title} — ${L.empty.synthesis.body}`, "1, 2, 3"],
    ["Empty state: no reports", `${L.empty.reports.title} — ${L.empty.reports.body}`, "1, 2, 3"],
    ["Empty state: no outline, with findings", `${L.empty.outlineMissing.title} — ${L.empty.outlineMissing.body}`, "—"],
    ["Empty state: no brief", `${L.empty.briefMissing.title} — ${L.empty.briefMissing.body}`, "—"],
    ["Removed state title", L.removedTitle, "8a"],
    ["Removed state body", L.removedBody("<path>"), "8a"],
    ["Link back to the set", L.backToSet("<set title>"), "8a, 8b"],
    ["Deletion toast title", L.removedToastTitle, "8a"],
    ["Deletion toast body", L.removedToastBody("<path>"), "8a"],
    ["Not-found state title", L.notFoundTitle, "8b"],
    ["Not-found state body", L.notFoundBody("<set id>", "<path>"), "8b"],
    ["Set-level error mark (in place of the status)", L.setErrorMark, "9"],
    ["Set-level error title", L.setErrorTitle, "9"],
    ["Set-level error body: unparseable manifest", L.setErrorBody["unparseable"]({ code: "unparseable", recordedStatus: null }), "9"],
    ["Set-level error body: unknown status", L.setErrorBody["bad-status"]({ code: "bad-status", recordedStatus: "<status>" }), "—"],
    ["Set-level error body: no status", L.setErrorBody["bad-status"]({ code: "bad-status", recordedStatus: null }), "—"],
    ["Set-level error link", "Open manifest.md", "9"],
  ];
  return { fixed, mine };
}

function LabelTable({ rows }) {
  return (
    <div className="ac-md-tablewrap">
      <table className="ac-md-table ac-rlabels">
        <thead><tr><th>Mark or state</th><th>Text</th><th>Renderings</th></tr></thead>
        <tbody>
          {rows.map(([k, v, where], i) => (
            <tr key={i}><td>{k}</td><td><span className="ac-rlabels__text">{v}</span></td><td className="mono">{where}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ResearchDesignIndex() {
  const { fixed, mine } = researchLabelRows();
  const top = RESEARCH_RENDERINGS.filter((r) => !r.parent);
  return (
    <div className="ac-page ac-rindex">
      <div className="ac-pagehead">
        <div className="ac-pagehead__l">
          <div className="ac-rset__eyebrow"><TypeGlyph type="topic-research" size={16}/> Design · topic research</div>
          <h1>Topic-research set page — fourteen fixed renderings</h1>
          <div className="ac-pagehead__sub" style={{color:"var(--ac-fg-muted)"}}>
            Each rendering is the full app frozen in one state. Groupings 4, 6 and 8 have no rendering of their own.
          </div>
        </div>
      </div>

      <ol className="ac-rindex__list">
        {top.map((r) => (
          <li key={r.n} className={`ac-rindex__item ${r.group ? "ac-rindex__item--group" : ""}`}>
            {r.group ? (
              <>
                <div className="ac-rindex__group">{r.n}. {r.name}</div>
                <ol className="ac-rindex__sub">
                  {RESEARCH_RENDERINGS.filter((c) => c.parent === r.n).map((c) => <RenderingLink key={c.n} r={c}/>)}
                </ol>
              </>
            ) : <RenderingLink r={r} bare/>}
          </li>
        ))}
      </ol>

      <h2 className="ac-md-h2" style={{marginTop:36}}>Labels</h2>
      <p className="ac-rindex__note">Every mark and state the renderings use, with its exact text. Angle-bracketed parts are filled in.</p>
      <h3 className="ac-md-h3">Fixed by the brief</h3>
      <LabelTable rows={fixed}/>
      <h3 className="ac-md-h3">Worded in this design</h3>
      <LabelTable rows={mine}/>
    </div>
  );
}

// Row link: the whole entry opens the rendering.
function RenderingLink({ r, bare }) {
  const card = (
    <a className="ac-rindex__card" href={`#/design/topic-research/${r.n}`}>
      <span className="ac-rindex__link">{r.n}. {r.name}</span>
      <span className="ac-rindex__shows" style={{display:"block"}}>{r.shows}</span>
      <span className="ac-rindex__route mono" style={{display:"block"}}>#/design/topic-research/{r.n}</span>
    </a>
  );
  return bare ? card : <li className="ac-rindex__subitem">{card}</li>;
}

Object.assign(window, {
  RESEARCH_RENDERINGS, researchRendering, researchRenderingRoute, researchRenderingToast,
  ResearchRendering, ResearchDesignIndex,
});
