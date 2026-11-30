//! Keyboard/mouse suppression ownership across activation transitions.
use crate::mapping::Input;
use std::collections::BTreeMap;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Edge {
    Pass,
    Suppress,
    Press,
    Release,
}

#[derive(Default)]
pub struct Ownership {
    held: BTreeMap<Input, bool>,
}

impl Ownership {
    /// A press owns its matching release, even after deactivation.
    pub fn edge(&mut self, input: Input, down: bool, capture: bool) -> Edge {
        if down {
            if let Some(owned) = self.held.get(&input) {
                return if *owned { Edge::Suppress } else { Edge::Pass };
            }
            self.held.insert(input, capture);
            if capture { Edge::Press } else { Edge::Pass }
        } else if self.held.remove(&input) == Some(true) {
            Edge::Release
        } else {
            Edge::Pass
        }
    }

    pub fn has_captured_keys(&self) -> bool {
        self.held.values().any(|owned| *owned)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn owned_release_stays_owned_after_deactivation() {
        let mut state = Ownership::default();
        let key = Input::Key(65);
        assert_eq!(state.edge(key, true, true), Edge::Press);
        assert_eq!(state.edge(key, true, false), Edge::Suppress);
        assert_eq!(state.edge(key, false, false), Edge::Release);
        assert!(!state.has_captured_keys());
    }
    #[test]
    fn previously_passed_key_cannot_be_stolen_by_repeat() {
        let mut state = Ownership::default();
        let key = Input::Key(65);
        assert_eq!(state.edge(key, true, false), Edge::Pass);
        assert_eq!(state.edge(key, true, true), Edge::Pass);
        assert_eq!(state.edge(key, false, true), Edge::Pass);
        assert_eq!(state.edge(key, true, true), Edge::Press);
    }
}
