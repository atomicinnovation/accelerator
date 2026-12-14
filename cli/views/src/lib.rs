//! Every context's set presenters, assembled for the server that serves
//! each as a set view.

use std::sync::Arc;

use corpus::set::page::SetPresenter;
use research_views::topic_presenter::TopicPresenter;

#[must_use]
pub fn presenters() -> Vec<Arc<dyn SetPresenter>> {
    vec![Arc::new(TopicPresenter)]
}
