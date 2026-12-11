import os
import shutil
import unittest
from src.assistant import HRPolicyAssistant


class TestHRPolicyAssistant(unittest.TestCase):
    def setUp(self):
        self.test_tickets = "data/test_hr_tickets.json"
        shutil.copy("data/hr_tickets.json", self.test_tickets)
        self.bot = HRPolicyAssistant(tickets_path=self.test_tickets)

    def tearDown(self):
        if os.path.exists(self.test_tickets):
            os.remove(self.test_tickets)

    def test_scenario_1_direct_grounded_citation(self):
        """Scenario 1: Direct lookup with complete slots returns exact handbook citation."""
        resp = self.bot.step("What is the daily meal per diem for International travel?")
        self.assertIn("[Section 2.2: Daily Meal Per Diem & Incidentals]", resp)
        self.assertIn("$95/day", resp)

    def test_scenario_2_ambiguity_clarification_multiturn(self):
        """Scenario 2: Ambiguous query triggers targeted follow-up questions until resolved."""
        r1 = self.bot.step("What is my hotel reimbursement limit?")
        self.assertIn("Domestic", r1)
        self.assertIn("International", r1)

        r2 = self.bot.step("Domestic")
        self.assertIn("employee grade", r2.lower())

        r3 = self.bot.step("L3")
        self.assertIn("[Section 2.1: Hotel & Lodging Reimbursement Limits]", r3)
        self.assertIn("$200/night", r3)

    def test_scenario_3_mid_conversation_correction(self):
        """Scenario 3: User corrects an earlier parameter mid-conversation and policy re-evaluates."""
        self.bot.step("What is the flight class policy for a 4 hour flight for grade L3?")
        r2 = self.bot.step("Actually make it an 8 hour flight instead")
        self.assertIn("Updated", r2)
        self.assertIn("[Section 2.3: Flight Class & Advance Booking Policy]", r2)
        self.assertIn("Premium Economy", r2)

    def test_scenario_4_profile_lookup_and_ticket_creation(self):
        """Scenario 4: Profile lookup + policy cap violation -> confirmed mock HR ticket write."""
        r1 = self.bot.step("I am EMP101 and I want to carry forward 7 days of annual leave.")
        self.assertIn("[Section 1.1: Annual Earned Leave (AL)]", r1)
        self.assertIn("Leave Carry-Forward Exception", r1)

        r2 = self.bot.step("Yes, please confirm")
        self.assertIn("HR-2026-", r2)
        self.assertIn("Open - Pending HR Review", r2)

    def test_scenario_5_benefits_eligibility_probation(self):
        """Scenario 5: Lookup probation employee profile and verify L&D stipend ineligibility."""
        r1 = self.bot.step("Can EMP104 claim the L&D stipend?")
        self.assertIn("[Section 3.2: Learning & Development (L&D) Stipend]", r1)
        self.assertIn("not eligible", r1.lower())

    def test_negative_1_invalid_employee_id(self):
        """Negative Test 1: Non-existent Employee ID is caught cleanly without hallucinating."""
        resp = self.bot.step("Check annual leave for EMP999")
        self.assertIn("could not find Employee ID", resp)

    def test_negative_2_out_of_scope_request(self):
        """Negative Test 2: Out-of-scope query is politely declined."""
        resp = self.bot.step("Can you help me file my personal income tax return?")
        self.assertIn("outside the Employee Handbook scope", resp)

    def test_negative_3_ticket_cancellation(self):
        """Negative/Edge Test 3: User declines HR ticket creation; no ticket is written."""
        r1 = self.bot.step("I am EMP101 and I want to carry forward 7 days of annual leave.")
        self.assertIn("Leave Carry-Forward Exception", r1)

        r2 = self.bot.step("No thanks, cancel that")
        self.assertIn("cancelled", r2.lower())
        self.assertIsNone(self.bot.state.pending_ticket)

    def test_edge_4_anonymous_ticket_then_id_supply(self):
        """Edge Test 4: User confirms ticket before giving Employee ID, then supplies ID."""
        r1 = self.bot.step(
            "I am a full-time L3 employee with 12 months tenure and want to carry forward 10 days of annual leave."
        )
        self.assertIn("Leave Carry-Forward Exception", r1)

        r2 = self.bot.step("Yes, go ahead")
        self.assertIn("Employee ID", r2)

        r3 = self.bot.step("EMP102")
        self.assertIn("HR-2026-", r3)
        self.assertIn("EMP102", r3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
