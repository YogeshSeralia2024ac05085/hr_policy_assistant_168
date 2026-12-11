import json
import os
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import pandas as pd


class HRBackendTools:
    """Mock backend services for employee profile lookup and HR exception ticket creation."""

    def __init__(
        self,
        profiles_path: str = "data/employee_profiles.csv",
        tickets_path: str = "data/hr_tickets.json",
    ):
        self.profiles_path = profiles_path
        self.tickets_path = tickets_path
        self.profiles_df = pd.read_csv(self.profiles_path)

    def get_employee_profile(self, emp_id: str) -> Optional[Dict[str, Any]]:
        if not emp_id:
            return None
        match = self.profiles_df[
            self.profiles_df["emp_id"].str.upper() == emp_id.strip().upper()
        ]
        if match.empty:
            return None
        return match.iloc[0].to_dict()

    def list_tickets(self, emp_id: Optional[str] = None) -> List[Dict[str, Any]]:
        if not os.path.exists(self.tickets_path):
            return []
        with open(self.tickets_path, "r", encoding="utf-8") as f:
            tickets = json.load(f)
        if emp_id:
            return [t for t in tickets if t["emp_id"].upper() == emp_id.strip().upper()]
        return tickets

    def create_hr_ticket(
        self, emp_id: str, section_id: str, ticket_type: str, details: str
    ) -> Dict[str, Any]:
        emp = self.get_employee_profile(emp_id)
        if not emp:
            return {"status": "error", "message": f"Employee ID '{emp_id}' not found in HR directory."}

        tickets = self.list_tickets()
        next_num = 1001 + len(tickets)
        ticket_id = f"HR-2026-{next_num}"
        new_ticket = {
            "ticket_id": ticket_id,
            "emp_id": emp["emp_id"],
            "section_id": section_id,
            "ticket_type": ticket_type,
            "details": details,
            "status": "Open - Pending HR Review",
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        tickets.append(new_ticket)
        with open(self.tickets_path, "w", encoding="utf-8") as f:
            json.dump(tickets, f, indent=2)
        return {"status": "success", "ticket": new_ticket}
