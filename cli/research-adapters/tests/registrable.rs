use research::sources::ports::RegistrableDomains as _;
use research::sources::registrable::RegistrableDomain;
use research_adapters::registrable::PublicSuffixDomains;

fn of(host: &str) -> Option<String> {
    PublicSuffixDomains
        .of(host)
        .map(|domain| domain.as_str().to_owned())
}

#[test]
fn hosts_under_one_registered_name_share_a_registrable_domain() {
    for host in ["journals.plos.org", "dx.plos.org", "plos.org"] {
        assert_eq!(of(host).as_deref(), Some("plos.org"), "{host}");
    }
    assert_eq!(
        of("www.sciencedirect.com").as_deref(),
        Some("sciencedirect.com")
    );
}

#[test]
fn a_multi_label_public_suffix_is_kept_whole() {
    assert_eq!(of("www.example.co.uk").as_deref(), Some("example.co.uk"));
}

#[test]
fn each_site_on_a_shared_hosting_suffix_is_its_own_domain() {
    assert_eq!(of("alice.github.io").as_deref(), Some("alice.github.io"));
    assert_ne!(of("alice.github.io"), of("bob.github.io"));
}

#[test]
fn a_host_is_compared_without_case_or_a_trailing_dot() {
    assert_eq!(of("WWW.Nature.COM.").as_deref(), Some("nature.com"));
}

#[test]
fn a_bare_public_suffix_or_an_empty_host_has_no_registrable_domain() {
    for host in ["", "com", "co.uk", "github.io"] {
        assert_eq!(of(host), None, "{host:?}");
    }
}

#[test]
fn an_ip_address_is_its_own_registrable_domain() {
    assert_eq!(of("93.184.216.34").as_deref(), Some("93.184.216.34"));
    assert_eq!(
        PublicSuffixDomains.of("93.184.216.34"),
        Some(RegistrableDomain::new("93.184.216.34"))
    );
}
