from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List


@dataclass
class ConversationState:
    """Tracks multi-turn dialogue state, resolved slots, ambiguity, and pending confirmations."""
    emp_id: Optional[str] = None
    employee_profile: Optional[Dict[str, Any]] = None
    active_section_id: Optional[str] = None
    category: Optional[str] = None
    slots: Dict[str, Any] = field(default_factory=dict)
    missing_slots: List[str] = field(default_factory=list)
    pending_ticket: Optional[Dict[str, Any]] = None
    history: List[Dict[str, str]] = field(default_factory=list)

    def update_slots(self, extracted: Dict[str, Any]) -> List[str]:
        """Updates slots and returns list of keys whose values changed (corrections)."""
        changed_keys = []
        for key, val in extracted.items():
            if val is not None and val != "":
                old_val = self.slots.get(key)
                if old_val is not None and old_val != val:
                    changed_keys.append(key)
                self.slots[key] = val
        return changed_keys

    def reset_pending_ticket(self):
        self.pending_ticket = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
