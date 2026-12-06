#[test]
fn an_arxiv_ticket_presented_to_doi_is_a_mismatch() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_ticket(
        "1-aaaaaa",
        &SeededTicket::absent(&search_binding("graphs", 10), 20, 10),
    );

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "1-aaaaaa"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MISMATCH: ticket 1-aaaaaa was issued by fetch arxiv; \
         drop --ticket and re-run the call\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_doi_ticket_presented_with_another_doi_is_a_mismatch() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "1-aaaaaa",
        &SeededTicket::absent(&doi_binding("10.1145/3448016.3457556"), 20, 10),
    );

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "1-aaaaaa"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MISMATCH: ticket 1-aaaaaa was issued for metadata \
         10.1145/3448016.3457556 (differing: doi); re-present it with that \
         call, or drop --ticket\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_malformed_ticket_is_a_usage_error_before_any_request() {
    let project = Project::new();
    let server = proceedings_server();

    let run = fetch(&project, &server, &presenting(PROCEEDINGS, "42"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_MALFORMED: expected a ticket such as 42-9f1c2a (got \
         '42')\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}

#[test]
fn a_ticket_another_call_is_presenting_is_a_usage_error() {
    let project = Project::new();
    let server = proceedings_server();
    project.seed_service_ticket(
        PUBLIC,
        "4-dddddd",
        &SeededTicket::live(&doi_binding(PROCEEDINGS), 20),
    );
    let _elsewhere = project.hold_service_ticket(PUBLIC, "4-dddddd");

    let run =
        fetch(&project, &server, &presenting(PROCEEDINGS, "4-dddddd"), &[]);

    assert_eq!(run.code, Some(2), "{}", run.stderr);
    assert_eq!(
        run.stderr,
        "E_DOI_TICKET_LIVE: ticket 4-dddddd is already being presented by \
         another call; use that call's output, or re-present it once that \
         call has returned\n"
    );
    assert_eq!(server.hits(&works(PROCEEDINGS)), 0);
}
