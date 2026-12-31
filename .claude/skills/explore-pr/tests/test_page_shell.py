import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

SHELL = Path(__file__).resolve().parent.parent / "assets/page.html"
INLINE_MARKDOWN_CONTAINER = re.compile(
    r'class="([^"]*)"[^>]*>\$\{md\([^)]*,\s*true\)'
)


def test_inline_markdown_never_sits_directly_in_a_markdown_block():
    containers = INLINE_MARKDOWN_CONTAINER.findall(SHELL.read_text())

    blocks = [classes for classes in containers if "md" in classes.split()]
    assert containers
    assert blocks == []


def chapter_layout():
    shell = SHELL.read_text()
    start = shell.index("function vChapter(ch) {")
    body = shell[start : shell.index("\n}\n", start)]
    return body[body.index("return `") :]


def test_a_chapter_names_its_terms_in_its_strip_before_the_prose_using_them():
    layout = chapter_layout()

    strip = layout.index("designStrip(ch)")
    assert "ch.domain" in renderer("designStrip")
    assert "glossary" not in layout
    for prose in ("Why it exists", "${ba}"):
        assert strip < layout.index(prose), prose


def test_a_chapter_names_what_it_introduces_in_a_strip_not_a_wall_of_cards():
    layout = chapter_layout()

    assert "designSection" not in renderer("vChapter")
    strip = layout.index("designStrip(ch)")
    assert layout.index('class="figs"') < strip


def test_a_passage_badges_what_the_tour_shows_first_in_its_strip_not_cards():
    passage = passage_layout()
    strip = renderer("passageStrip")

    assert "introduced" not in passage
    assert "firstHere: EVIDENCE.shownAt(item.id)[0] === passage.id" in strip
    assert "passageTerms().firstAt(term) === passage.id" in strip


def test_a_decision_met_in_the_tour_does_not_list_where_else_it_is_shown():
    card = renderer("decisionCard")

    assert "opts.compact" in card
    assert "compact ? '' : shownAt(d)" in card


def test_what_a_passage_carries_peeks_at_its_entry_in_reference():
    link = renderer("carriedLink")

    assert "#tour-" not in link
    assert "data-peek" in link
    assert "itemAddress(carried.kind, carried.id)" in link


def passage_layout():
    return renderer("essentialNoteHtml")


def test_a_passage_says_what_it_shows_before_anything_else():
    passage = passage_layout()
    strip = renderer("passageStrip")

    assert passage.index("passageStrip(p)") < passage.index("p.fit")
    assert "EVIDENCE.carriedBy(passage)" in strip
    assert "passageTerms().at(passage)" in strip


def test_a_passage_gives_its_role_then_why_then_the_risk_then_the_checks():
    passage = passage_layout()

    order = [
        passage.index(part)
        for part in (
            "md(p.fit)",
            "md(p.why)",
            "md(p.risk)",
            "passageChecks(p)",
        )
    ]
    assert order == sorted(order)


def test_an_essential_passage_no_longer_narrates_its_code():
    passage = passage_layout()

    assert "p.note" not in passage
    assert "p.check ?" not in SHELL.read_text()


def test_each_weight_has_its_own_margin_note():
    note = renderer("marginNoteHtml")

    for drawn in (
        "essentialNoteHtml(",
        "supportingNoteHtml(",
        "routineNoteHtml(",
    ):
        assert drawn in note, drawn
    assert "passageExtrasHtml(p, view)" in note


def test_a_supporting_passage_shows_its_note_what_it_carries_and_a_control():
    note = renderer("supportingNoteHtml")

    assert "md(p.note, true)" in note
    assert "passageStrip(p)" in note
    assert "passageControl(p, { compact: true })" in note


def test_a_routine_passage_shows_only_its_number_and_a_control():
    note = renderer("routineNoteHtml")

    assert "passageStrip" not in note
    assert "md(" not in note
    assert "passageControl(p, { compact: true })" in note


def test_a_run_of_routine_passages_shares_one_note_read_all_at_once():
    run = renderer("routineRunHtml")

    assert "routine passages" in run
    assert "data-read-run=" in run
    assert "Read all" in run


def test_a_chapter_reads_its_passages_as_frames_tests_part_last():
    layout = chapter_layout()
    reading = renderer("readingHtml")

    assert "readingHtml(ch)" in layout
    assert "ReadingFrames.framesOf(" in reading
    assert "ReadingFrames.testsPartFrom(" in reading
    assert "Tests that pin it" in reading
    assert "Tests that pin it" not in layout


def test_a_frame_heads_its_file_then_draws_its_segments():
    frame = renderer("frameHtml")

    assert 'class="frame"' in frame
    assert 'data-frame-file="${esc(frame.file)}"' in frame
    assert "data-coverage-of=" in renderer("tourFrameHeadHtml")
    assert "frameExtrasHtml(frame, view)" in frame
    assert "data-pending-frame" in frame


def test_all_files_draws_a_file_as_one_frame_of_every_passage_in_it():
    pane = renderer("filePane")

    assert "fileFrameOf(path)" in pane
    assert (
        "fileFrameOf = path => ReadingFrames.fileFrame(path, PASSAGES"
        in SHELL.read_text()
    )
    assert "FILES_VIEW)" in pane
    assert 'id="file-code"' in pane


def test_all_files_notes_only_ledger_rows_and_findings_in_the_code():
    notes = renderer("annotationsFor")

    assert "C.ledger" in notes
    assert "C.findings" in notes
    assert "passage" not in notes


def test_a_passage_number_in_all_files_links_to_the_tour():
    number = SHELL.read_text().split("const passageNumberHtml = ")[1][:400]

    assert "FILES_VIEW" in number
    assert "addressOf('tour-' + PASSAGE_CHAPTER[p.id]" in number


def test_a_segment_draws_its_rows_so_line_marks_work_unchanged():
    segment = renderer("segmentRowsHtml")

    assert "rowHtml(" in segment
    assert "lineAttrs(path, r)" in segment


def test_a_fold_unfolds_and_lines_read_elsewhere_name_their_passage():
    gap = renderer("gapRowHtml")

    assert "data-unfold=" in gap
    assert "data-elsewhere=" in gap
    assert "passageLink(" in gap


def test_a_chapter_card_counts_its_passages_by_weight_and_the_lines_they_own():
    assert "weightTally(c)" in renderer("vTour")
    shell = SHELL.read_text()
    assert "ownedLines(p)" in shell.split("const linesOf = ")[1][:200]
    assert "p.owns" in shell.split("const ownedLines = ")[1][:200]


def test_a_check_asks_a_question_and_says_what_a_problem_looks_like():
    checks = renderer("passageChecks")

    assert "md(c.question)" in checks
    assert "whereBtn(c.where)" in checks
    assert "md(c.problem, true)" in checks


def test_a_passage_marks_the_lines_to_focus_on_in_its_code():
    assert "pointsByLine(p.focus)" in renderer("segmentHtml")
    assert "focusRow(" in renderer("segmentRowsHtml")
    slice_of_code = renderer("codeSlice")

    assert "focusRow(" in slice_of_code
    assert "JSON.stringify([path, start, end, side, opts])" in slice_of_code


def test_a_decision_and_an_abstraction_list_the_passages_that_show_them():
    assert "shownAt(d)" in renderer("decisionCard")
    assert "shownAt(a)" in renderer("abstractionCard")


def test_a_passage_is_marked_as_one_for_what_observes_the_tour():
    segment = renderer("segmentHtml")

    assert (
        "<div class=\"segment${readAsFamily ? ' family-segment' : ''}\""
        '${inTour && firstLeg ? ` id="passage-${esc(p.id)}"`' in segment
    )
    assert 'data-passage="${esc(p.id)}"' in segment
    assert '<div class="margin-note">' in renderer("marginNoteHtml")
    assert "ctl('passage:' + p.id, passageKind(p)" in renderer("passageControl")


def test_an_old_address_of_a_stop_or_a_replaced_decision_lands_on_its_heir():
    assert "ItemAddresses.current(id, C.targetRenames)" in renderer(
        "landOnItem"
    )


def test_what_a_passage_carries_can_be_reached_from_it():
    shell = SHELL.read_text()

    for target in ('id="dec-', 'id="abs-', 'id="inv-', 'id="risk-'):
        assert target in shell, target
    assert "anchor(id)" in renderer("peekContent")
    assert "landOnItem(currentItem)" in renderer("land")


def test_the_rail_takes_its_sections_from_the_review_sections_model():
    assert "ReviewSections.of(C, customViews)" in renderer("routes")
    assert "ReviewSections.routeFor(" in renderer("parseHash")


def test_each_catalogue_draws_the_cards_its_items_are_reached_by():
    cards = {
        "vDecisions": ("decisionCard", 'id="dec-'),
        "vAbstractions": ("abstractionCard", 'id="abs-'),
        "invariantRow": (None, 'id="inv-'),
        "riskRow": (None, 'id="risk-'),
    }
    for view, (card, element) in cards.items():
        if card:
            assert card in renderer(view), view
            assert element in renderer(card), card
        else:
            assert element in renderer(view), view
    assert "invariantRow" in renderer("vInvariants")
    assert "riskRow" in renderer("vInvariants")


def test_the_tests_catalogue_keeps_the_criteria_and_lists_every_test():
    tests = renderer("vTests")

    assert "C.acs" in tests
    assert "CATALOGUE.tests" in tests


def test_a_chapter_lists_its_items_one_line_each_opening_in_place():
    chapter = renderer("vChapter")

    for kind in ("invariant", "risk", "test"):
        assert f"peekLink('{kind}'" in chapter, kind
    assert "invariantRow(" not in chapter
    assert "riskRow(" not in chapter


def test_a_link_can_open_any_catalogue_already_filtered():
    shell = SHELL.read_text()

    assert "data-jump-finding" not in shell
    assert "closest('[data-jump]')" in shell
    assert "dataset.filter" in shell


def renderer(name):
    shell = SHELL.read_text()
    start = shell.index(f"function {name}(")
    return shell[start : shell.index("\n}\n", start)]


def test_how_to_use_a_figure_is_said_in_its_legend_not_by_the_page():
    shell = SHELL.read_text()

    assert "traceHint" not in shell
    assert "trace-hint" not in shell


def test_a_figure_shows_what_the_kit_wrote_about_its_symbols():
    assert "f.symbols || ''" in renderer("figDiagram")
    assert "f.symbols || ''" in renderer("figSelfDrawn")
    assert "symbols: live.symbolsOf(spec, scene)" in renderer("liveDiagram")


def test_the_page_lays_out_and_routes_no_graph_of_its_own():
    shell = SHELL.read_text()

    assert "function figFlow" not in shell
    assert "GraphRoutes" not in shell
    assert not (SHELL.parent / "graph-routes.js").exists()


def test_the_page_starts_tracing_graphs_once_it_loads():
    assert "DiagramKit.attachTracing(document)" in SHELL.read_text()


def test_rendered_markdown_links_its_chapter_and_passage_references():
    markdown = renderer("md")

    assert "ProseReferences.link(" in markdown
    assert markdown.count("return ") == markdown.count("return linked(") + 1


def test_a_figure_the_kit_laid_out_is_drawn_by_the_kit():
    assert "'scene' in f ? figDiagram" in renderer("figureBody")
    drawing = renderer("figDiagram")

    assert "DiagramKit.svgOf(f.scene" in drawing
    assert "resolveLink: diagramLink" in drawing


def test_a_diagram_link_opens_a_chapter_a_line_or_an_address():
    link = renderer("diagramLink")

    assert "'#tour-'" in link
    assert "'data-open': w.path" in link
    assert "https?:" in link


def test_the_page_draws_no_generated_graph_of_its_own():
    shell = SHELL.read_text()

    assert "function relationsFigure" not in shell
    assert "function moduleMap" not in shell
    assert "figureHtml(d.relations)" in shell
    assert shell.count("figureHtml(C.moduleMap)") == 2


def test_figures_appear_only_where_they_explain_something():
    shell = SHELL.read_text()

    assert "In pictures" not in shell
    assert "function vPictures" not in shell
    assert "function allFigures" not in shell


def test_the_page_names_every_view_that_draws_a_figure():
    views = renderer("figureViews")

    assert "'overview'" in views
    assert "'design'" in views
    assert "'tour-' + ch.id" in views
    assert "figureViews: () =>" in SHELL.read_text()


def test_the_page_draws_only_comparisons_and_raw_svg_itself():
    shell = SHELL.read_text()

    for gone in (
        "function figTree",
        "function figMatrix",
        "function figTimeline",
    ):
        assert gone not in shell, gone
    assert "const FIGURES = { svg: figSvg, compare: figCompare };" in shell


def test_a_figure_whose_notation_draws_itself_is_drawn_from_its_spec():
    body = renderer("figureBody")

    assert "DiagramKit.NOTATIONS" in body
    assert "htmlOf(f, { resolveLink: diagramLink })" in renderer("figSelfDrawn")


def test_a_view_can_have_any_diagram_laid_out_and_drawn_in_the_page():
    shell = SHELL.read_text()
    drawn = renderer("liveDiagram")

    assert "diagram: liveDiagram, drawInto" in shell
    assert "DiagramKit.live" in drawn
    assert "live.problemsIn(spec)" in drawn
    assert "await live.laidOut(spec)" in drawn
    assert "figureHtml(" in drawn


def test_a_diagram_that_cannot_be_drawn_says_why_where_it_would_be():
    drawn = renderer("liveDiagram")

    assert "built without the layout engine" in drawn
    assert "fig-error" in drawn


def test_an_element_being_drawn_into_says_so_until_it_is_done():
    into = renderer("drawInto")

    assert "data-drawing" in into
    assert "removeAttribute('data-drawing')" in into


def test_the_page_names_its_custom_views():
    assert "customViews: () =>" in SHELL.read_text()


def test_a_drawing_too_wide_for_half_the_row_is_given_the_whole_row():
    layout = renderer("figureHtml")
    spans = renderer("spansTheRow")

    assert "spansTheRow(f)" in layout
    assert "f.wide" in spans
    assert "f.scene.width > WIDEST_IN_HALF_A_ROW" in spans
    assert "const WIDEST_IN_HALF_A_ROW = " in SHELL.read_text()


def test_a_drawing_wider_than_its_row_shrinks_to_fit_within_a_limit():
    shell = SHELL.read_text()

    assert "--natural-width:${f.scene.width}px" in renderer("figDiagram")
    assert (
        "max-width: 100%" in shell[shell.index(".fig-scroll svg.dk {") :][:200]
    )
    assert "min-width: calc(var(--natural-width) * .6)" in shell


def test_a_comparison_names_each_side_once():
    side = renderer("figCompare")

    assert "withoutItsSide(sub.title, label)" in side
    stripped = renderer("withoutItsSide")
    assert "[:\u2014\u2013-]" in stripped


def test_views_use_the_width_of_the_screen_and_prose_keeps_a_readable_measure():
    shell = SHELL.read_text()
    view = shell[shell.index("\n.view {") :].split("\n")[1]

    assert "max-width" not in view
    assert ".md > :is(p, ul, ol, blockquote" in shell
    assert (
        "max-width: 72ch" in shell[shell.index(".md > :is(p, ul, ol") :][:160]
    )


def test_a_passage_with_a_wide_figure_shows_it_across_the_row_above_its_code():
    segment = renderer("segmentHtml")

    assert "spansTheRow(p.figure)" in renderer("wideFigureHtml")
    assert '<div class="stop-figure">' in renderer("wideFigureHtml")
    assert segment.index("wideFigureHtml(p)") < segment.index('class="code')
    shell = SHELL.read_text()
    assert ".stop-figure, .stop-head { grid-column: 1 / -1; }" in shell


def test_your_notes_open_with_a_freeform_box_then_the_cards_then_the_export():
    notes = renderer("vNotes")
    layout = notes[notes.index("return `") :]

    assert "map(noteCard)" in notes
    parts = ('id="general-notes"', "${cards}", 'id="notes-md"')
    order = [layout.index(part) for part in parts]
    assert order == sorted(order)


def test_your_notes_take_their_items_from_the_review_notes_model():
    assert "ReviewNotes.entries(" in renderer("noteEntries")
    assert "ReviewNotes.markdown(" in renderer("notesMarkdown")


def test_a_change_of_state_refreshes_your_notes_in_place():
    state = renderer("onStateChange")

    assert "render()" not in state
    assert "refreshNotes()" in state


def test_the_design_reads_as_an_article_then_asks_for_a_sign_off():
    design = renderer("vDesign")

    for gone in (
        "abs-grid",
        "decisionCard",
        "principlesTable",
        "extensionTable",
    ):
        assert gone not in design, gone
    assert design.index("map(articleSection)") < design.index("design-overall")


def test_a_design_without_an_article_sends_the_reader_to_the_catalogues():
    design = renderer("vDesign")

    assert 'href="#decisions"' in design
    assert 'href="#abstractions"' in design


def test_an_excerpt_in_the_article_claims_no_lines_read():
    block = renderer("articleBlock")

    assert "codeSlice(b.file, b.start, b.end, b.side || 'new'" in block
    assert "pad: 0, focus: b.focus" in block
    assert "after.design = " in SHELL.read_text()


def test_an_aside_names_each_item_it_refers_to():
    assert "b.refs" in renderer("articleBlock")


def test_the_overview_sends_the_reader_to_the_design_article():
    overview = renderer("vOverview")

    assert "Read how the change is designed" in overview
    assert "decisionEntries()" not in overview


def test_a_finding_says_where_it_came_from_and_what_it_builds_on():
    row = renderer("findingRow")

    for part in ("sourceChip(f)", "f.extends", "f.alsoRaisedIn", "f.chapter"):
        assert part in row, part


def test_findings_can_be_narrowed_and_counted_by_source():
    findings = renderer("vFindings")

    assert "sel('source'" in findings
    assert "bySource" in findings


def test_a_jump_to_a_merged_finding_opens_the_finding_it_joined():
    assert (
        "C.findingAliases"
        in SHELL.read_text()[
            SHELL.read_text().index("closest('[data-jump]')") :
        ][:600]
    )


def test_a_chapter_lists_its_findings_once_and_compactly():
    chapter = renderer("vChapter")

    assert "New observations" not in chapter
    assert "Prior findings here" not in chapter
    assert "Findings here" in chapter
    assert "findingsHere(ch)" in chapter


def test_verdicts_on_renamed_targets_are_carried_over_with_their_head():
    shell = SHELL.read_text()

    assert "TargetRenames.pending(" in renderer("carryOverRenames")
    assert "preserveHead: true" in renderer("carryOverRenames")
    assert "opts.preserveHead" in shell[shell.index("  put(target") :][:600]


def test_readiness_gives_the_assessment_then_the_gates_then_your_verdict():
    readiness = renderer("vReadiness")
    layout = readiness[readiness.index("return `") :]

    parts = ("${assessment}", 'id="gates"', "ctl('decision'")
    order = [layout.index(part) for part in parts]
    assert order == sorted(order)
    assert "What stands in the way" in layout


def test_the_gates_come_from_the_readiness_model_and_refresh_in_place():
    assert "Readiness.gates(C" in renderer("readinessGates")
    assert "refreshReadiness()" in renderer("onStateChange")
    assert "principlesTable(" in renderer("gateCard")
    assert "jumpLink(" in renderer("gateCard")


def test_the_overview_keeps_a_readiness_strip_and_gives_up_the_verdict():
    overview = renderer("vOverview")

    assert "ctl('decision'" not in overview
    assert "readinessStrip()" in overview
    assert 'href="#readiness"' in renderer("readinessStrip")


def test_a_missing_decision_log_reads_so_and_never_counts_against_readiness():
    shell = SHELL.read_text()

    assert "absent: ['c-none', 'no decision log']" in shell
    assert "['not-met', 'needs-you', 'met'].map(" in renderer("readinessCounts")


def test_a_decision_shows_its_standing_against_the_decision_log():
    shell = SHELL.read_text()
    card = renderer("decisionCard")

    assert "const LOG_CHIP = {" in shell
    assert "unlogged: ['c-warn', 'not in the log']" in shell
    assert "LOG_CHIP[log]" in card
    assert "Because (decision log)" in card
    assert "Decision log" in card and "d.logNote" in card


def test_a_decision_peeked_at_keeps_its_standing_against_the_log():
    shell = SHELL.read_text()

    assert "const withItsChapter = ({ item, chapter, ...rest })" in shell


def test_the_decisions_catalogue_filters_by_standing_against_the_log():
    shell = SHELL.read_text()
    catalogue = renderer("vDecisions")

    assert (
        "decisions: { assessment: '', chapter: '', verdict: '', log: '' }"
        in (shell)
    )
    assert "C.decisionLog" in catalogue
    assert "filterSelect('decisions', 'log'" in catalogue
    assert "['broken', 'not enforced or not found']" in catalogue
    assert "'needs-you': ['drifted', 'unchecked', 'unlogged']" in shell
    assert "['needs-you', 'drifted, unchecked or not in the log']" in (
        catalogue
    )


def test_the_page_draws_the_shape_of_a_view_while_its_content_loads():
    main = re.search(
        r"<main id=\"main\"([^>]*)>(.*?)</main>", SHELL.read_text()
    )
    attributes, body = main.groups()
    skeletons = re.findall(r"<span class=\"skeleton[^\"]*\"[^>]*>", body)

    assert 'aria-busy="true"' in attributes
    assert "Loading the pull request" in body
    assert "loading" not in re.findall(r'class="([^"]*)"', body)
    assert len(skeletons) >= 3
    assert all('aria-hidden="true"' in skeleton for skeleton in skeletons)


SKILLS = SHELL.parents[2]
STYLE = re.compile(r"<style>(.*?)</style>", re.DOTALL)
CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECLARATION = re.compile(
    r"^(?:async )?(?:function\*?|const|let|var|class) (\w+)", re.MULTILINE
)
SHARED_NAME = re.compile(r"\b(?:root|window|globalThis)\.([A-Za-z]\w*) = ")
LIBRARY_NAMES = {"marked", "hljs"}
DRAWN_CLASSES = re.compile(r'class="([^"]*)"')
INTERPOLATION = re.compile(r"\$\{[^}]*\}")


def rules():
    css = CSS_COMMENT.sub("", STYLE.search(SHELL.read_text())[1])
    return CSS_RULE.findall(css)


def names_shared_with_the_page():
    assets = SHELL.parent.glob("*.js")
    kit = (SKILLS / "diagram-kit/lib").glob("*.js")
    return LIBRARY_NAMES.union(
        *(SHARED_NAME.findall(path.read_text()) for path in (*assets, *kit))
    )


class InlineScripts(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.sources = []
        self._inside = False
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self._inside = tag == "script" and not attrs
        if self._inside:
            self.sources.append("")

    def handle_endtag(self, tag):
        self._inside = False

    def handle_data(self, data):
        if self._inside:
            self.sources[-1] += data


def test_no_name_the_page_declares_hides_a_library_or_a_model():
    declared = {
        name
        for script in InlineScripts(SHELL.read_text()).sources
        for name in DECLARATION.findall(script)
    }

    shared = names_shared_with_the_page()
    assert {"ProseReferences", "DiagramKit"} <= shared
    assert "md" in declared
    assert declared & shared == set()


def classes_notations_draw():
    drawn = (SKILLS / "diagram-kit/lib").glob("*.js")
    self_drawn = SKILLS.glob("draw-*/notation.js")
    return {
        name
        for path in (*drawn, *self_drawn)
        for written in DRAWN_CLASSES.findall(path.read_text())
        for name in INTERPOLATION.sub(" ", written).split()
    }


def classes_styled_wherever_they_appear():
    selectors = (
        selector.strip()
        for names, _ in rules()
        for selector in names.split(",")
    )
    return {
        match[1]
        for selector in selectors
        if (match := re.match(r"\.([\w-]+)[^\s>+~]*$", selector))
    }


def test_no_class_of_the_page_also_styles_what_a_notation_draws():
    drawn, styled = (
        classes_notations_draw(),
        classes_styled_wherever_they_appear(),
    )

    assert "mark" in drawn
    assert "chip" in styled
    assert drawn & styled == set()


def clears_the_bars(anchor):
    return any(
        "[id]" in selector or f'[id^="{anchor}"]' in selector
        for selector, body in rules()
        if "scroll-margin-top" in body
    )


def test_every_item_an_address_opens_lands_below_the_bars():
    places = SHELL.read_text().split("const PLACE_ANCHORS = [", 1)[1]
    anchors = re.findall(r"'([\w-]+-)'", places.partition("]")[0])

    assert "design-" in anchors
    landing = [*anchors, "term-", "test-"]
    assert [each for each in landing if not clears_the_bars(each)] == []


def test_only_what_the_filters_stay_above_lands_below_them():
    under_filters = [
        selector
        for selector, body in rules()
        if "scroll-margin-top" in body and "--filters-h" in body
    ]

    assert len(under_filters) == 1
    assert ".filters ~ [id]" in under_filters[0]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_finding_without_a_line_is_recorded_at_its_file_alone():
    shell = SHELL.read_text()
    source = re.search(r"^const findingMeta = .*$", shell, re.MULTILINE)[0]
    asked = "[{file: 'a.rs', start: null}, {file: 'a.rs', start: 3}, {}]"

    said = subprocess.run(
        [
            "node",
            "-p",
            f"{source} {asked}.map(f => findingMeta(f).where).join()",
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    assert said.stdout.strip() == "a.rs,a.rs:3,"
