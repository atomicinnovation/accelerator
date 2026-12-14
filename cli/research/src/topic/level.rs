//! The level a level note sits at in its pair's research tree.

use crate::topic::counts::StoredCount;
use crate::topic::layout::lineage::Lineage;

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct Level(u32);

impl Level {
    #[must_use]
    pub const fn of(stamp: &StoredCount, lineage: &Lineage) -> Self {
        match stamp {
            StoredCount::Count(level) if *level > 0 => Self(*level),
            StoredCount::Count(_)
            | StoredCount::Missing
            | StoredCount::Unreadable(_) => Self(lineage.level()),
        }
    }

    #[must_use]
    pub const fn get(self) -> u32 {
        self.0
    }
}

#[cfg(test)]
mod tests {
    use super::Level;
    use crate::topic::counts::StoredCount;
    use crate::topic::layout::lineage::Lineage;

    fn lineage(text: &str) -> Lineage {
        Lineage::parse(text).unwrap_or_else(Lineage::root)
    }

    #[test]
    fn an_unstamped_level_is_its_lineage_s_level() {
        assert_eq!(
            Level::of(&StoredCount::Missing, &lineage("3-1-2")).get(),
            3
        );
    }

    #[test]
    fn a_stamped_level_is_its_count() {
        assert_eq!(
            Level::of(&StoredCount::Count(2), &lineage("3-1-2")).get(),
            2
        );
    }

    #[test]
    fn an_unreadable_or_zero_level_stamp_is_its_lineage_s_level() {
        for stamp in [
            StoredCount::Unreadable("deep".to_owned()),
            StoredCount::Count(0),
        ] {
            assert_eq!(
                Level::of(&stamp, &lineage("2-1")).get(),
                2,
                "{stamp:?}"
            );
        }
    }
}
