#[path = "build/frontend_dist.rs"]
mod frontend_dist;

use frontend_dist::{
    declare_the_frontend_watch_cfg, watch_the_built_frontend,
    FrontendEmbedding, FRONTEND_DIST_REL,
};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    declare_the_frontend_watch_cfg(&mut std::io::stdout())?;
    let is_embed = std::env::var("CARGO_FEATURE_EMBED_DIST").is_ok();
    if is_embed {
        let manifest = std::env::var("CARGO_MANIFEST_DIR")?;
        let dist_dir = std::path::Path::new(&manifest).join(FRONTEND_DIST_REL);
        let dist_index = dist_dir.join("index.html");
        assert!(
            dist_index.exists(),
            "frontend/dist/index.html not found — \
             run `npm run build` in cli/visualiser/frontend/ \
             before `cargo build` (or use `--features dev-frontend` to \
             skip embedding and serve from disk instead)"
        );
        let embedding =
            FrontendEmbedding::from_cargo_profile(&std::env::var("PROFILE")?);
        watch_the_built_frontend(embedding, &mut std::io::stdout())?;
    }
    println!("cargo:rerun-if-changed=build.rs");
    Ok(())
}
