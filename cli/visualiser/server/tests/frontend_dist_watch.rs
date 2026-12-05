#[path = "../build/frontend_dist.rs"]
mod frontend_dist;

use std::error::Error;

use frontend_dist::{
    declare_the_frontend_watch_cfg, watch_the_built_frontend, FrontendEmbedding,
};

const DIST_WATCH: &str = "cargo:rerun-if-changed=../frontend/dist";
const WATCHED_CFG: &str = "cargo:rustc-cfg=frontend_dist_watched";

fn instructions(
    embedding: FrontendEmbedding,
) -> Result<Vec<String>, Box<dyn Error>> {
    let mut out = Vec::new();
    watch_the_built_frontend(embedding, &mut out)?;
    Ok(String::from_utf8(out)?.lines().map(str::to_owned).collect())
}

#[test]
fn only_a_release_build_embeds_the_frontend() {
    assert_eq!(
        FrontendEmbedding::from_cargo_profile("release"),
        FrontendEmbedding::Embedded
    );
    assert_eq!(
        FrontendEmbedding::from_cargo_profile("debug"),
        FrontendEmbedding::ReadAtRuntime
    );
}

#[test]
fn an_embedding_build_reruns_when_the_built_frontend_changes(
) -> Result<(), Box<dyn Error>> {
    assert_eq!(
        instructions(FrontendEmbedding::Embedded)?,
        vec![DIST_WATCH.to_owned(), WATCHED_CFG.to_owned()]
    );
    Ok(())
}

#[test]
fn a_build_reading_the_frontend_at_runtime_ignores_its_changes(
) -> Result<(), Box<dyn Error>> {
    assert_eq!(
        instructions(FrontendEmbedding::ReadAtRuntime)?,
        Vec::<String>::new()
    );
    Ok(())
}

#[test]
fn the_crate_may_ask_whether_the_built_frontend_is_watched(
) -> Result<(), Box<dyn Error>> {
    let mut out = Vec::new();
    declare_the_frontend_watch_cfg(&mut out)?;
    assert_eq!(
        String::from_utf8(out)?,
        "cargo:rustc-check-cfg=cfg(frontend_dist_watched)\n"
    );
    Ok(())
}
