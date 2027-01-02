// Topic-research set page — persistent set navigation beside one member.
//
// Reached for any doc type whose registry entry declares
// `set.presentation === "set-page"`. The set is built from its raw files by
// window.RSET.buildSet (research-set-model.jsx).
//
// Every mark and state's text lives in RSET_LABELS so the design index can
// list exactly what the page shows.

const rsetEnc = encodeURIComponent;

const RSET_KIND_PHRASES = {
  "brief": "a brief", "outline": "an outline", "synthesis": "a synthesis",
  "finding": "a finding", "level-note": "a level note", "report": "a report",
};
const RSET_TOP_LEVEL = "the set's top level";
const RSET_EXPECTED_DIRECTORIES = {
  "brief": RSET_TOP_LEVEL, "outline": RSET_TOP_LEVEL, "synthesis": RSET_TOP_LEVEL,
  "finding": "findings/", "level-note": "findings/", "report": "reports/",
};
const RSET_EXPECTED_NAMES = {
  "brief": "brief.md", "outline": "outline.md", "synthesis": "synthesis.md",
  "finding": "NN-question-profile.md",
  "level-note": "<finding>.levels/<lineage>.md",
  "report": "a visible name ending in lower-case .md, directly in reports/",
};
const rsetSetsKindTo = (r, document) => `has kind '${r.kind}'; set 'kind' to '${document}'`;

const RSET_LABELS = {
  // Status + reopened
  reopened: "reopened",
  setErrorMark: "set error in manifest.md",
  // Staleness (synthesis and reports)
  stale: "stale",
  staleRounds: (c, n) => `covers ${c} of ${n} rounds`,
  staleReopened: "written before reopening",
  reportReopened: "may be out of date: the set has been reopened",
  // Coverage
  coverage: { answered: "answered", partial: "partial" },
  // Findings
  depth: (n) => `depth ${n}`,
  round: (n) => `round ${n}`,
  unassigned: "unassigned profile",
  level: (n) => `level ${n}`,
  noFollowUps: "no follow-ups",
  followUps: "follow-ups",
  // Groups
  unmatchedGroup: "Unmatched findings",
  unmatchedNote: "question not in the outline",
  unrecognisedGroup: "Unrecognised documents",
  unrecognisedMark: "unrecognised",
  kindPhrase: (kind) => RSET_KIND_PHRASES[kind] || `a ${kind}`,
  expectedDirectory: (kind) => RSET_EXPECTED_DIRECTORIES[kind] || "its kind's place",
  expectedName: (kind) => RSET_EXPECTED_NAMES[kind] || "a name ending in lower-case .md",
  reasons: {
    "unparseable": () => "frontmatter could not be parsed",
    "not-member-kind": (r) => `kind “${r.kind}” is not a member kind`,
    "no-kind": () => "no kind declared",
    "misplaced": (r) => `${RSET_LABELS.kindPhrase(r.kind)} belongs in ${RSET_LABELS.expectedDirectory(r.kind)}`,
    "misnamed": (r) => `name not accepted for ${RSET_LABELS.kindPhrase(r.kind)}: expected ${RSET_LABELS.expectedName(r.kind)}`,
    "orphaned": (r) => `no recognised finding at ${r.findingPath}`,
  },
  unknownReason: (r) => `not recognised (${r.code})`,
  reason: (r) => (RSET_LABELS.reasons[r.code] || RSET_LABELS.unknownReason)(r),
  documentRemedies: {
    "unparseable": () => "its frontmatter cannot be parsed; fix its frontmatter",
    "no-kind": (r, document) => `names no kind; add 'kind: ${document}' to its frontmatter`,
    "not-member-kind": rsetSetsKindTo,
    "misplaced": rsetSetsKindTo,
    "misnamed": (r, document, exactNameTaken) => {
      if (r.kind !== document) return rsetSetsKindTo(r, document);
      const fix = exactNameTaken ? `remove it or merge it into ${document}.md` : `rename it to ${document}.md`;
      return `is not named exactly ${document}.md; ${fix}`;
    },
  },
  unknownDocumentRemedy: (r) => `code ${r.code}`,
  documentRemedy: (standing, document) =>
    (RSET_LABELS.documentRemedies[standing.reason.code] || RSET_LABELS.unknownDocumentRemedy)(standing.reason, document, standing.exactNameTaken),
  briefUnrecognised: (path, remedyLabel) => `${path} is not recognised (${remedyLabel}), so only web is researched`,
  // Empty states
  empty: {
    outline:   { title: "No outline yet",   body: "Research rounds are planned in outline.md once the brief is settled." },
    findings:  { title: "No findings yet",  body: "Findings appear here as each round is researched." },
    synthesis: { title: "No synthesis yet", body: "synthesis.md is written once the findings are in." },
    reports:   { title: "No reports yet",   body: "Reports answer questions from the corpus once there is one." },
    outlineMissing: { title: "No outline.md", body: "Every finding is unmatched; the outline must be named exactly outline.md." },
    briefMissing:   { title: "No brief.md",   body: "Only web is researched; the brief must be named exactly brief.md." },
    outlineUnreadable: (path) => `${path} could not be read, so no finding can be matched to a question`,
    outlineUnrecognised: (path, remedyLabel) => `${path} is not recognised (${remedyLabel}), so no finding can be matched to a question`,
  },
  // Document states
  removedTitle: "Document removed",
  removedBody: (p) => `${p} was deleted from disk while you were reading it.`,
  removedToastTitle: "Document deleted",
  removedToastBody: (p) => `${p} was deleted from disk.`,
  notFoundTitle: "No document at this path",
  notFoundBody: (set, p) => `${set} has no member at ${p}.`,
  backToSet: (t) => `Back to ${t}`,
  setErrorTitle: "Set manifest unreadable",
  setErrorBody: {
    "unparseable": () => "manifest.md has frontmatter that could not be parsed, so this set has no status. Every member is still listed.",
    "bad-status": (e) => e.recordedStatus == null
      ? "manifest.md names no status, so this set has no status. Every member is still listed."
      : `manifest.md has status “${e.recordedStatus}”, which is not a set status, so this set has no status. Every member is still listed.`,
  },
  // Outline
  focusNoFindings: "not yet researched",
  outlineSummary: (r, i, done, pairs) => `${r} round${r === 1 ? "" : "s"} · ${i} outline item${i === 1 ? "" : "s"} · ${done} of ${pairs} pairs researched`,
  ticked: "ticked",
  unticked: "unticked",
  alsoAsked: (rounds) => `also asked in round${rounds.length > 1 ? "s" : ""} ${rounds.join(", ")}`,
  pair: { researched: "researched", outstanding: "outstanding", skipped: "skipped" },
  // Sources
  sourcesEmpty: "No sources found.",
  rejectedTier: "unrecognised tier",
  unread: (n) => n === 1 ? "1 line in this section could not be read" : `${n} lines in this section could not be read`,
};

// URL of the set (path null) or of one member. `state` pins a fixed fixture
// variant (used by links inside the design renderings).
function rsetHref(setId, path, state) {
  let h = `#/library/topic-research/${rsetEnc(setId)}`;
  if (path) h += "/" + path.split("/").map(rsetEnc).join("/");
  if (state) h += `?state=${rsetEnc(state)}`;
  return h;
}

function rsetVariant(setId, state) {
  const v = state && window.RESEARCH_SET_VARIANTS[state];
  return v && v.setId === setId ? v : null;
}

function rsetFiles(setId, state) {
  const v = rsetVariant(setId, state);
  return v ? v.files : window.RESEARCH_SETS[setId] || null;
}

// ── Marks ──────────────────────────────────────────────────────────────────
function RsetMark({ kind, children, title }) {
  return <span className={`ac-rmark ac-rmark--${kind}`} title={title}>{children}</span>;
}

function StaleMark({ set, item, detail = true }) {
  if (!item || !item.stale) return null;
  const why = item.staleBecause === "reopened"
    ? RSET_LABELS.staleReopened
    : RSET_LABELS.staleRounds(item.roundsCovered, set.roundCount);
  if (!detail) return <RsetMark kind="stale" title={why}>{RSET_LABELS.stale}</RsetMark>;
  // One two-part badge: the mark, then its detail — same height as every chip.
  return (
    <span className="ac-rmark ac-rmark--stale ac-rmark--split">
      <span className="ac-rmark__k">{RSET_LABELS.stale}</span>
      <span className="ac-rmark__v">{why}</span>
    </span>
  );
}

function CoverageMark({ coverage }) {
  if (!coverage) return null;
  return <RsetMark kind={`cov-${coverage}`}>{RSET_LABELS.coverage[coverage] || coverage}</RsetMark>;
}

function ReportReopenedMark() {
  return (
    <span className="ac-rmark-note">
      <Icon name="alert" size={11}/>
      <span>{RSET_LABELS.reportReopened}</span>
    </span>
  );
}

function UnrecognisedReason({ doc }) {
  return <span className="ac-rmark-reason">{RSET_LABELS.reason(doc.unrecognised)}</span>;
}

function RsetEmpty({ which }) {
  const e = RSET_LABELS.empty[which];
  return (
    <div className="ac-rset__empty">
      <div className="ac-rset__empty-t">{e.title}</div>
      <div className="ac-rset__empty-b">{e.body}</div>
    </div>
  );
}

function RsetPathNote({ path, text }) {
  return (
    <div className="ac-rset__empty">
      <div className="ac-rset__empty-b"><span className="mono">{path}</span>{text.slice(path.length)}</div>
    </div>
  );
}

// ── Navigation ─────────────────────────────────────────────────────────────
function RsetNavItem({ href, active, children, className = "" }) {
  return (
    <a href={href}
       className={`ac-rset__item ${active ? "is-active" : ""} ${className}`}
       aria-current={active ? "page" : undefined}>
      {children}
    </a>
  );
}

function RsetNavSection({ title, count, children, note }) {
  return (
    <section className="ac-rset__section">
      <h2 className="ac-rset__section-h">
        <span>{title}</span>
        {count != null && <span className="ac-rset__section-n">{count}</span>}
      </h2>
      {note && <div className="ac-rset__section-note">{note}</div>}
      {children}
    </section>
  );
}

function RsetLevelNotes({ finding, href, openPath }) {
  if (!finding.levels.length) return null;
  return (
    <ul className="ac-rset__levels" aria-label="Level notes">
      {finding.levels.map((l) => (
        <li key={l.path}>
          <RsetNavItem href={href(l.path)} active={openPath === l.path} className="ac-rset__level">
            <span className="ac-rset__level-top">
              <span className="ac-rset__lineage">{l.lineage}</span>
              <span className="ac-rset__level-n">{RSET_LABELS.level(l.level)}</span>
            </span>
            <span className="ac-rset__level-q">{l.title}</span>
            {l.followUps.length === 0
              ? <span className="ac-rset__fu-none">{RSET_LABELS.noFollowUps}</span>
              : (
                <span className="ac-rset__fu">
                  <span className="ac-rset__fu-h">{RSET_LABELS.followUps}</span>
                  {l.followUps.map((q, i) => <span key={i} className="ac-rset__fu-q">{q}</span>)}
                </span>
              )}
          </RsetNavItem>
        </li>
      ))}
    </ul>
  );
}

function RsetFindingRow({ f, href, openPath, openFinding, showQuestion }) {
  return (
    <li>
      <RsetNavItem href={href(f.path)} active={openPath === f.path} className="ac-rset__finding">
        {showQuestion && <span className="ac-rset__item-l">{f.question}</span>}
        <span className="ac-rset__finding-meta">
          <span className="ac-rset__profile">{f.profile}</span>
          <span className="ac-rset__depth">{RSET_LABELS.depth(f.depth)}</span>
          {f.round != null && <span className="ac-rset__round">{RSET_LABELS.round(f.round)}</span>}
          {f.unassigned && <RsetMark kind="unassigned">{RSET_LABELS.unassigned}</RsetMark>}
        </span>
      </RsetNavItem>
      {openFinding === f && <RsetLevelNotes finding={f} href={href} openPath={openPath}/>}
    </li>
  );
}

// Findings grouped under their focus area (one question, every outline item
// that asks it). One row per finding, labelled by profile, with its depth.
function RsetNavFindings({ set, href, openPath, openFinding }) {
  if (!set.findings.length) return <RsetEmpty which="findings"/>;
  return (
    <div className="ac-rset__focus-list">
      {set.focusAreas.map((fa) => (
        <div key={fa.id} className="ac-rset__focus">
          <div className="ac-rset__focus-h">
            <span className="ac-rset__focus-id">{fa.id}</span>
            <span className="ac-rset__focus-q">{fa.question}</span>
          </div>
          <div className="ac-rset__focus-rounds">
            {fa.rounds.length > 1 ? `rounds ${fa.rounds.join(", ")}` : RSET_LABELS.round(fa.rounds[0])}
          </div>
          {fa.findings.length === 0
            ? <div className="ac-rset__focus-none">{RSET_LABELS.focusNoFindings}</div>
            : (
              <ul className="ac-rset__list">
                {fa.findings.map((f) => (
                  <RsetFindingRow key={f.path} f={f} href={href} openPath={openPath} openFinding={openFinding}/>
                ))}
              </ul>
            )}
        </div>
      ))}
    </div>
  );
}

// ── Outline by round (the outline's own view) ──────────────────────────────
function RsetPair({ pair, href }) {
  const inner = (
    <>
      <span className="ac-pair__p">{pair.profile}</span>
      <span className="ac-pair__s">{RSET_LABELS.pair[pair.state]}</span>
    </>
  );
  return pair.finding
    ? <a className={`ac-pair ac-pair--${pair.state}`} href={href(pair.finding.path)}>{inner}</a>
    : <span className={`ac-pair ac-pair--${pair.state}`}>{inner}</span>;
}

function RsetOutlineRounds({ set, href }) {
  const rounds = set.outline.rounds;
  const items = rounds.flatMap((r) => r.items);
  const pairs = [...new Map(items.flatMap((it) => it.pairs.map((p) => [`${it.focusArea.id}|${p.profile}`, p]))).values()];
  const done = pairs.filter((p) => p.state === "researched").length;
  return (
    <div className="ac-outline">
      <div className="ac-outline__summary">{RSET_LABELS.outlineSummary(rounds.length, items.length, done, pairs.length)}</div>
      {rounds.map((r) => (
        <section key={r.n} className="ac-outline__round" aria-labelledby={`round-${r.n}`}>
          <h2 id={`round-${r.n}`} className="ac-md-h2">Round {r.n}</h2>
          <ul className="ac-outline__items">
            {r.items.map((it, i) => {
              const others = it.focusArea.rounds.filter((n) => n !== r.n);
              return (
                <li key={i} className={`ac-oitem ${it.ticked ? "is-ticked" : ""}`}>
                  <span className="ac-oitem__box" aria-hidden="true">{it.ticked && <Icon name="check" size={11}/>}</span>
                  <div className="ac-oitem__body">
                    <div className="ac-oitem__q">
                      <span className="ac-oitem__fa">{it.focusArea.id}</span> {it.question}
                    </div>
                    <div className="ac-oitem__meta">
                      <span className="ac-oitem__tick">{it.ticked ? RSET_LABELS.ticked : RSET_LABELS.unticked}</span>
                      {others.length > 0 && <span className="ac-oitem__also">{RSET_LABELS.alsoAsked(others)}</span>}
                    </div>
                    <ul className="ac-oitem__pairs" aria-label="Profiles">
                      {it.pairs.map((p) => <li key={p.profile}><RsetPair pair={p} href={href}/></li>)}
                    </ul>
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}

function RsetOutlineSlot({ set, href, is }) {
  const outline = set.outline;
  if (!outline) return <RsetEmpty which={set.findings.length ? "outlineMissing" : "outline"}/>;
  if (outline.standing === "unrecognised") {
    return (
      <RsetPathNote path={outline.path}
        text={RSET_LABELS.empty.outlineUnrecognised(outline.path, RSET_LABELS.documentRemedy(outline, "outline"))}/>
    );
  }
  return (
    <>
      <RsetNavItem href={href(outline.path)} active={is(outline.path)}>
        <span className="ac-rset__item-l">Outline</span>
        <span className="ac-rset__item-path">outline.md</span>
      </RsetNavItem>
      {!outline.readable && <RsetPathNote path={outline.path} text={RSET_LABELS.empty.outlineUnreadable(outline.path)}/>}
    </>
  );
}

function RsetNav({ set, openPath, state }) {
  const href = (p) => rsetHref(set.id, p, state);
  const is = (p) => openPath === p;
  const openFinding = openPath ? window.RSET.findingOf(set, openPath) : null;
  return (
    <nav className="ac-rset__nav" aria-label="Research set">
      <header className="ac-rset__head">
        <div className="ac-rset__eyebrow"><TypeGlyph type="topic-research" size={16}/> Topic research</div>
        <a className="ac-rset__title" href={href(null)}>{set.title}</a>
        <div className="ac-rset__statusrow">
          {set.error
            ? <RsetMark kind="error">{RSET_LABELS.setErrorMark}</RsetMark>
            : <StatusBadge status={set.status} docType="topic-research"/>}
          {set.reopened && <RsetMark kind="reopened">{RSET_LABELS.reopened}</RsetMark>}
        </div>
        {!set.error && (
          <div className="ac-rset__meta">
            {set.roundCount} round{set.roundCount === 1 ? "" : "s"} · {set.findings.length} finding{set.findings.length === 1 ? "" : "s"}
          </div>
        )}
      </header>

      <RsetNavSection title="Set">
        <ul className="ac-rset__list">
          <li>
            <RsetNavItem href={href("manifest.md")} active={is("manifest.md")}>
              <span className="ac-rset__item-l">Manifest</span>
              <span className="ac-rset__item-path">manifest.md</span>
            </RsetNavItem>
          </li>
          {set.brief ? (
            <li>
              {set.brief.standing === "recognised" ? (
                <RsetNavItem href={href(set.brief.path)} active={is(set.brief.path)}>
                  <span className="ac-rset__item-l">Brief</span>
                  <span className="ac-rset__item-path">brief.md</span>
                </RsetNavItem>
              ) : (
                <RsetPathNote path={set.brief.path}
                  text={RSET_LABELS.briefUnrecognised(set.brief.path, RSET_LABELS.documentRemedy(set.brief, "brief"))}/>
              )}
            </li>
          ) : (
            <li><RsetEmpty which="briefMissing"/></li>
          )}
          <li>
            <RsetOutlineSlot set={set} href={href} is={is}/>
          </li>
          <li>
            {set.synthesis ? (
              <RsetNavItem href={href(set.synthesis.path)} active={is(set.synthesis.path)} className="ac-rset__item--stack">
                <span className="ac-rset__item-row">
                  <span className="ac-rset__item-l">Synthesis</span>
                  <span className="ac-rset__item-path">synthesis.md</span>
                </span>
                {set.synthesis.stale && <span className="ac-rset__marks"><StaleMark set={set} item={set.synthesis}/></span>}
              </RsetNavItem>
            ) : <RsetEmpty which="synthesis"/>}
          </li>
        </ul>
      </RsetNavSection>

      <RsetNavSection title="Findings" count={set.findings.length || null}>
        <RsetNavFindings set={set} href={href} openPath={openPath} openFinding={openFinding}/>
      </RsetNavSection>

      {set.unmatched.length > 0 && (
        <RsetNavSection title={RSET_LABELS.unmatchedGroup} count={set.unmatched.length} note={RSET_LABELS.unmatchedNote}>
          <ul className="ac-rset__list">
            {set.unmatched.map((f) => (
              <RsetFindingRow key={f.path} f={f} href={href} openPath={openPath} openFinding={openFinding} showQuestion/>
            ))}
          </ul>
        </RsetNavSection>
      )}

      <RsetNavSection title="Reports" count={set.reports.length || null}>
        {set.reports.length === 0 ? <RsetEmpty which="reports"/> : (
          <ul className="ac-rset__list">
            {set.reports.map((r) => (
              <li key={r.path}>
                <RsetNavItem href={href(r.path)} active={is(r.path)} className="ac-rset__item--stack">
                  <span className="ac-rset__item-l">{r.question}</span>
                  <span className="ac-rset__marks">
                    <CoverageMark coverage={r.coverage}/>
                    {r.stale && <StaleMark set={set} item={r}/>}
                  </span>
                  {r.reopened && <ReportReopenedMark/>}
                </RsetNavItem>
              </li>
            ))}
          </ul>
        )}
      </RsetNavSection>

      {set.unrecognisedMembers.length > 0 && (
        <RsetNavSection title={RSET_LABELS.unrecognisedGroup} count={set.unrecognisedMembers.length}>
          <ul className="ac-rset__list">
            {set.unrecognisedMembers.map((d) => (
              <li key={d.path}>
                <RsetNavItem href={href(d.path)} active={is(d.path)} className="ac-rset__item--stack">
                  <span className="ac-rset__item-path ac-rset__item-path--wrap">{d.path}</span>
                  <UnrecognisedReason doc={d}/>
                </RsetNavItem>
              </li>
            ))}
          </ul>
        </RsetNavSection>
      )}
    </nav>
  );
}

// ── Sources ────────────────────────────────────────────────────────────────
// Replaces a topic-research document's literal `## Sources` section in place.
// Every element is its own node whose whole text is its label; the raw tier
// text (parentheses, semicolons) never appears in a rendered entry.
const TIER_MEANING = { "tier-1": "authoritative primary", "tier-2": "reputable secondary", "tier-3": "unvetted" };

function SourceEntry({ e }) {
  return (
    <li className="ac-source">
      <a className="ac-link ac-source__title" href={e.url} target="_blank" rel="noopener noreferrer">{e.title}</a>
      <div className="ac-source__line">
        {e.tier ? (
          <>
            <span className={`ac-tier ac-tier--${e.tier.base.slice(5)}`} title={TIER_MEANING[e.tier.base]}>{e.tier.base}</span>
            {e.tier.retracted && <span className="ac-smark ac-smark--retracted">retracted</span>}
            {e.tier.withdrawn && <span className="ac-smark ac-smark--withdrawn">withdrawn</span>}
            {e.tier.also.map((t) => <span key={t} className="ac-smark ac-smark--also">{`also ${t}`}</span>)}
          </>
        ) : (
          <span className="ac-tier-rejected">
            <span className="ac-tier-rejected__label">{RSET_LABELS.rejectedTier}</span>
            <span className="ac-tier-rejected__text">{e.tierText}</span>
          </span>
        )}
        {e.venue && <span className="ac-source__venue">{e.venue}</span>}
      </div>
      {e.meta.length > 0 && (
        <dl className="ac-source__meta">
          {e.meta.map((m, i) => (
            <div key={i} className="ac-source__meta-row">
              <dt>{m.key}</dt>
              <dd>{m.value}</dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  );
}

function UnreadLines({ lines, defaultOpen }) {
  if (!lines.length) return null;
  return (
    <details className="ac-sources__unread" open={defaultOpen || undefined}>
      <summary>
        <Icon name="chevron-right" size={12} className="ac-sources__chev"/>
        <span>{RSET_LABELS.unread(lines.length)}</span>
      </summary>
      <pre className="ac-sources__lines">{lines.map((l, i) => <span key={i} className="ac-sources__line">{l}{"\n"}</span>)}</pre>
    </details>
  );
}

function SourcesSection({ parsed, unreadOpen }) {
  if (parsed.state === "absent") return null;
  const empty = parsed.entries.length === 0 && (parsed.state === "declared-empty" || parsed.unread.length === 0);
  return (
    <section className="ac-sources" aria-label="Sources">
      <h2 className="ac-md-h2">Sources</h2>
      {parsed.entries.length > 0 && (
        <ul className="ac-sources__list">
          {parsed.entries.map((e, i) => <SourceEntry key={i} e={e}/>)}
        </ul>
      )}
      {empty && <p className="ac-sources__empty">{RSET_LABELS.sourcesEmpty}</p>}
      <UnreadLines lines={parsed.unread} defaultOpen={unreadOpen}/>
    </section>
  );
}

// ── Open document ──────────────────────────────────────────────────────────
function RsetFrontmatter({ fm }) {
  const show = (v) => Array.isArray(v) ? (v.length ? v.join(", ") : "[]") : String(v);
  return (
    <div className="ac-fm">
      {Object.entries(fm).map(([k, v]) => v != null && (
        <React.Fragment key={k}>
          <div className="ac-fm__k">{k}:</div>
          <div className="ac-fm__v">{show(v)}</div>
        </React.Fragment>
      ))}
    </div>
  );
}

function RsetBody({ set, doc, state, frozen }) {
  const href = (p) => rsetHref(set.id, p, state);
  if (set.outline && set.outline.standing === "recognised" && set.outline.path === doc.path) {
    const parts = window.RSET.splitOutlineBody(doc.body);
    if (parts.hasRounds) {
      return (
        <div className="ac-md">
          {renderMarkdown(parts.before)}
          <RsetOutlineRounds set={set} href={href}/>
          {renderMarkdown(parts.after)}
        </div>
      );
    }
  }
  const src = window.RSET.parseSources(doc.body || "");
  if (src.state === "absent") return <div className="ac-md">{renderMarkdown(doc.body || "")}</div>;
  return (
    <div className="ac-md">
      {renderMarkdown(src.before)}
      <SourcesSection parsed={src} unreadOpen={!!(frozen && frozen.sourcesOpen)}/>
      {renderMarkdown(src.after)}
    </div>
  );
}

function RsetMember({ set, doc, state, frozen }) {
  const fm = doc.fm || {};
  const report = set.reports.find((r) => r.path === doc.path);
  const synth = set.synthesis && set.synthesis.path === doc.path ? set.synthesis : null;
  return (
    <article className="ac-rset__article">
      <div className="ac-rset__dochead">
        <div className="ac-rset__docpath">{set.id}/{doc.path}</div>
        <h1 className="ac-rset__doctitle">{doc.title}</h1>
        <div className="ac-rset__chips">
          {doc.unrecognised && (
            <span className="ac-rmark ac-rmark--unrecognised ac-rmark--split">
              <span className="ac-rmark__k">{RSET_LABELS.unrecognisedMark}</span>
              <span className="ac-rmark__v">{RSET_LABELS.reason(doc.unrecognised)}</span>
            </span>
          )}
          {doc.kind && !doc.unrecognised && <Chip tone="neutral">{doc.kind}</Chip>}
          {fm.status && !set.error && <StatusBadge status={fm.status} docType="topic-research"/>}
          {report && <CoverageMark coverage={report.coverage}/>}
          {report && report.stale && <StaleMark set={set} item={report}/>}
          {synth && synth.stale && <StaleMark set={set} item={synth}/>}
          {fm.date && <Chip tone="neutral">{String(fm.date).slice(0, 10)}</Chip>}
        </div>
        {report && report.reopened && <div style={{marginTop:8}}><ReportReopenedMark/></div>}
      </div>
      {!doc.readable
        ? <RsetPathNote path={doc.path} text={RSET_LABELS.empty.outlineUnreadable(doc.path)}/>
        : (
          <>
            {doc.fmState === "ok" && <RsetFrontmatter fm={fm}/>}
            {doc.fmState === "malformed"
              ? <pre className="ac-rset__raw">{doc.raw}</pre>
              : <RsetBody set={set} doc={doc} state={state} frozen={frozen}/>}
          </>
        )}
    </article>
  );
}

// ── Page states ────────────────────────────────────────────────────────────
function RsetState({ tone, icon, title, children, back }) {
  return (
    <div className={`ac-rset__state ac-rset__state--${tone}`} role={tone === "error" ? "alert" : "status"}>
      <div className="ac-rset__state-icon" aria-hidden="true"><Icon name={icon} size={18}/></div>
      <div>
        <div className="ac-rset__state-t">{title}</div>
        <div className="ac-rset__state-b">{children}</div>
        {back && <div><a className="ac-topbar__btn ac-sort-btn ac-rset__state-link" href={back.href}><Icon name="chevron-left" size={13}/> {back.label}</a></div>}
      </div>
    </div>
  );
}

function RsetSetError({ set }) {
  const body = RSET_LABELS.setErrorBody[set.error.code](set.error);
  return (
    <RsetState tone="error" icon="alert" title={RSET_LABELS.setErrorTitle}>
      {body}{" "}
      <a className="ac-link" href={rsetHref(set.id, "manifest.md")}>Open manifest.md</a>
    </RsetState>
  );
}

// ── Page ───────────────────────────────────────────────────────────────────
// frozen: { removedPath, sourcesOpen } — fixed states for the design renderings.
function ResearchSetPage({ setId, member, state, frozen }) {
  const files = rsetFiles(setId, state);
  const variant = rsetVariant(setId, state);
  const unreadablePaths = variant ? variant.unreadable : undefined;
  const set = React.useMemo(
    () => files ? window.RSET.buildSet(setId, files, unreadablePaths) : null,
    [setId, files, unreadablePaths],
  );
  // Each member opens at its top; the set nav keeps its own scroll.
  const docRef = React.useRef(null);
  React.useLayoutEffect(() => { if (docRef.current) docRef.current.scrollTop = 0; }, [member, state]);
  if (!set) {
    return (
      <div className="ac-page">
        <div className="ac-empty">
          <div className="ac-empty__title">No research set called {setId}</div>
          <div className="ac-empty__body">Nothing under <span className="mono">meta/research/topics/{setId}/</span>.</div>
        </div>
      </div>
    );
  }
  const openPath = member || window.RSET.defaultMemberPath(set);
  const removed = !!(frozen && frozen.removedPath && frozen.removedPath === openPath);
  const doc = openPath && !removed ? set.docs[openPath] : null;
  const back = { href: rsetHref(set.id, null, state), label: RSET_LABELS.backToSet(set.title) };

  let content;
  if (removed) {
    content = (
      <RsetState tone="warn" icon="alert" title={RSET_LABELS.removedTitle} back={back}>
        <span className="mono">{openPath}</span>{RSET_LABELS.removedBody(openPath).slice(openPath.length)}
      </RsetState>
    );
  } else if (member && !doc) {
    content = (
      <RsetState tone="neutral" icon="doc" title={RSET_LABELS.notFoundTitle} back={back}>
        {set.id} has no member at <span className="mono">{member}</span>.
      </RsetState>
    );
  } else if (doc) {
    content = <RsetMember set={set} doc={doc} state={state} frozen={frozen}/>;
  }

  return (
    <div className="ac-rset">
      <RsetNav set={set} openPath={removed ? null : openPath} state={state}/>
      <div className="ac-rset__doc" ref={docRef}>
        <div className="ac-rset__docinner">
          {set.error && <RsetSetError set={set}/>}
          {content}
        </div>
      </div>
    </div>
  );
}

Object.assign(window, { ResearchSetPage, SourcesSection, rsetHref, rsetFiles, RSET_LABELS });
