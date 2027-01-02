//! The refusal every command that counts or consults a set shares when an
//! entry is named right but for its extension's case.

use std::path::Path;

use corpus::scan::DirReader;
use corpus::scan::DirectoryProbe;
use research_adapters::topic::read_misnamed_extensions;

use crate::plan_wording;

pub fn refuse_misnamed_extensions<F: DirReader + DirectoryProbe>(
    set_root: &Path,
    fs: &F,
) -> Result<(), String> {
    let misnamed = read_misnamed_extensions(set_root, fs)
        .map_err(|error| error.to_string())?;
    if misnamed.is_empty() {
        Ok(())
    } else {
        Err(plan_wording::misnamed_extensions(
            &misnamed,
            set_root,
            plan_wording::RE_RUN,
        ))
    }
}
