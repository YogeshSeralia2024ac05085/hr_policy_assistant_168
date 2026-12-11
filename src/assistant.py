import re
from typing import Dict, Any, Optional, Tuple
from src.retriever import PolicyRetriever
from src.state_manager import ConversationState
from src.tools import HRBackendTools


OUT_OF_SCOPE_KEYWORDS = [
    "tax return", "income tax", "salary hike", "stock price",
    "weather", "restaurant", "book a flight", "code review", "reset wifi"
]

SLOT_QUESTIONS = {
    "employee_grade": "What is your employee grade (e.g., L1, L2, L3, L4, L5) or your Employee ID (e.g., EMP101)?",
    "travel_type": "Is this for **Domestic** or **International** travel?",
    "flight_duration_hours": "How long is the flight (under 6 hours, or 6 hours or more)?",
    "parent_role": "Are you applying as the **Primary Caregiver** (maternity/adoption) or **Secondary Caregiver** (paternity/partner)?",
    "tenure_months": "How many months have you been with ApexNova (or share your Employee ID)?",
    "consecutive_days": "How many consecutive working days of sick leave are you taking?",
    "plan_tier": "Are you asking about **Employee-Only** coverage or the **Family Floater** plan?",
    "dependents": "How many dependents do you plan to enroll?",
    "employment_type": "Are you a confirmed **Full-Time** employee or currently on **Probation / Internship**?",
    "work_mode": "What is your official work mode: **Remote**, **Hybrid**, or **On-Site**?",
}


class HRPolicyAssistant:
    """Task-oriented conversational assistant for Group 168 (HR Policy Assistant)."""

    def __init__(
        self,
        handbook_path: str = "data/employee_handbook.json",
        profiles_path: str = "data/employee_profiles.csv",
        tickets_path: str = "data/hr_tickets.json",
    ):
        self.retriever = PolicyRetriever(handbook_path)
        self.tools = HRBackendTools(profiles_path, tickets_path)
        self.state = ConversationState()

    def _grade_band(self, grade: str) -> str:
        g = grade.upper().strip()
        if g in {"L1", "L2"}:
            return "L1-L2"
        if g in {"L3", "L4"}:
            return "L3-L4"
        return "L5+"

    def _extract_entities(self, text: str) -> Dict[str, Any]:
        t = text.lower()
        extracted: Dict[str, Any] = {}

        # Employee ID
        emp_match = re.search(r"\b(emp\d{3})\b", t)
        if emp_match:
            extracted["emp_id"] = emp_match.group(1).upper()

        # Grade
        grade_match = re.search(r"\b(l[1-6])\b", t)
        if grade_match:
            extracted["employee_grade"] = grade_match.group(1).upper()

        # Travel type
        if "international" in t or "abroad" in t or "london" in t or "overseas" in t:
            extracted["travel_type"] = "International"
        elif "domestic" in t or "local" in t or "within country" in t:
            extracted["travel_type"] = "Domestic"

        # Flight duration
        dur_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)", t)
        if dur_match:
            extracted["flight_duration_hours"] = float(dur_match.group(1))
        elif "under 6" in t or "short haul" in t:
            extracted["flight_duration_hours"] = 4.0
        elif "over 6" in t or "long haul" in t or "more than 6" in t:
            extracted["flight_duration_hours"] = 8.0

        # Parent role
        if any(k in t for k in ["primary", "maternity", "adoption"]):
            extracted["parent_role"] = "primary_caregiver"
        elif any(k in t for k in ["secondary", "paternity", "partner"]):
            extracted["parent_role"] = "secondary_caregiver"

        # Tenure
        ten_match = re.search(r"(\d+)\s*month", t)
        if ten_match:
            extracted["tenure_months"] = int(ten_match.group(1))

        # Consecutive sick days
        day_match = re.search(r"(\d+)\s*(?:consecutive\s*)?day", t)
        if day_match and ("sick" in t or self.state.active_section_id == "Section 1.2"):
            extracted["consecutive_days"] = int(day_match.group(1))

        # Insurance plan
        if "family" in t or "dependent" in t or "spouse" in t or "child" in t:
            extracted["plan_tier"] = "family_floater"
        elif "employee only" in t or "individual" in t or "just me" in t:
            extracted["plan_tier"] = "employee_only"

        dep_match = re.search(r"(\d+)\s*dependent", t)
        if dep_match:
            extracted["dependents"] = int(dep_match.group(1))

        # Employment type
        if "probation" in t or "intern" in t:
            extracted["employment_type"] = "Probation"
        elif "confirmed" in t or "full-time" in t or "full time" in t:
            extracted["employment_type"] = "Full-Time"

        # Work mode
        if "remote" in t or "work from home" in t or "wfh" in t:
            extracted["work_mode"] = "Remote"
        elif "hybrid" in t:
            extracted["work_mode"] = "Hybrid"
        elif "on-site" in t or "onsite" in t or "office" in t:
            extracted["work_mode"] = "On-Site"

        # Hotel rate / amount mentioned for exception check
        usd_match = re.search(r"\$\s*(\d+)", t)
        if usd_match:
            extracted["requested_amount_usd"] = int(usd_match.group(1))

        # Carry forward days requested
        cf_match = re.search(r"carry\s*forward\s*(\d+)|(\d+)\s*days?\s*carry", t)
        if cf_match:
            val = cf_match.group(1) or cf_match.group(2)
            extracted["carry_forward_days"] = int(val)

        return extracted

    def _is_out_of_scope(self, text: str) -> bool:
        t = text.lower()
        return any(kw in t for kw in OUT_OF_SCOPE_KEYWORDS)

    def _evaluate_policy(self, section: Dict[str, Any]) -> Tuple[str, Optional[Dict[str, Any]]]:
        """Generates grounded policy response with exact citation and optional ticket proposal."""
        sec_id = section["section_id"]
        title = section["title"]
        rules = section["rules"]
        slots = self.state.slots
        citation = f"[{sec_id}: {title}]"
        ticket_proposal = None

        if sec_id == "Section 1.1":
            band = self._grade_band(slots["employee_grade"])
            r = rules[band]
            msg = (
                f"Under **{citation}**, employees in grade band **{band}** receive **{r['annual_days']} days** "
                f"of Annual Earned Leave per year, with a maximum carry-forward of **{r['max_carry_forward']} days** "
                f"(minimum notice: {r['min_notice_days']} days)."
            )
            if self.state.employee_profile:
                bal = self.state.employee_profile["annual_leave_balance"]
                msg += f" Your current profile ({self.state.emp_id}) shows **{bal} days** remaining."
            req_cf = slots.get("carry_forward_days")
            if req_cf and req_cf > r["max_carry_forward"]:
                msg += (
                    f"\n\nYour requested carry-forward of **{req_cf} days** exceeds the **{r['max_carry_forward']}-day** cap. "
                    f"Per **[Section 4.1: Policy Exceptions & HR Service Desk Tickets]**, would you like me to raise a "
                    f"**Leave Carry-Forward Exception** ticket?"
                )
                ticket_proposal = {
                    "section_id": "Section 1.1",
                    "ticket_type": "Leave Carry-Forward Exception",
                    "details": f"Requesting carry-forward of {req_cf} days (exceeds {band} cap of {r['max_carry_forward']} days).",
                }
            return msg, ticket_proposal

        if sec_id == "Section 1.2":
            r = rules["all_grades"]
            days = slots.get("consecutive_days", 1)
            cert_note = (
                f"**A registered medical practitioner's certificate is mandatory** within 48 hours of return since your absence is {days} consecutive days (threshold: {r['medical_cert_threshold_days']}+ days)."
                if days >= r["medical_cert_threshold_days"]
                else f"No medical certificate is needed for {days} day(s); certificates are only required for {r['medical_cert_threshold_days']} or more consecutive working days."
            )
            msg = (
                f"Under **{citation}**, all full-time employees receive **{r['annual_days']} days** of paid Sick & Wellness Leave "
                f"per year (no carry-forward). {cert_note}"
            )
            return msg, None

        if sec_id == "Section 1.3":
            role = slots["parent_role"]
            tenure = int(slots["tenure_months"])
            r = rules[role]
            role_label = "Primary Caregiver" if role == "primary_caregiver" else "Secondary Caregiver"
            if tenure >= r["min_tenure_months"]:
                msg = (
                    f"Under **{citation}**, with **{tenure} months** of tenure, you are **eligible** for "
                    f"**{r['weeks']} weeks** of **{r['paid_percentage']}% paid {role_label} Leave** "
                    f"(minimum tenure required: {r['min_tenure_months']} months)."
                )
            else:
                msg = (
                    f"Under **{citation}**, **{role_label} Leave** ({r['weeks']} weeks) requires at least "
                    f"**{r['min_tenure_months']} months** of continuous service. At **{tenure} months**, you are not yet eligible."
                )
            return msg, None

        if sec_id == "Section 2.1":
            t_type = slots["travel_type"]
            band = self._grade_band(slots["employee_grade"])
            cap = rules[t_type][band]["max_per_night_usd"]
            msg = (
                f"Under **{citation}**, the hotel reimbursement limit for **{t_type}** travel in grade band "
                f"**{band}** is **${cap}/night** (excluding local occupancy taxes)."
            )
            req_amt = slots.get("requested_amount_usd")
            if req_amt and req_amt > cap:
                max_override = round(cap * 1.20, 2)
                if req_amt <= max_override:
                    msg += (
                        f"\n\nYour quoted rate of **${req_amt}/night** exceeds the **${cap}** cap but falls within the 20% peak-window "
                        f"override limit (${max_override}/night). Per **[Section 4.1: Policy Exceptions & HR Service Desk Tickets]**, "
                        f"would you like me to submit a **Travel Cap Override** ticket?"
                    )
                    ticket_proposal = {
                        "section_id": "Section 2.1",
                        "ticket_type": "Travel Cap Override",
                        "details": f"Requesting ${req_amt}/night for {t_type} travel (exceeds {band} cap of ${cap}/night).",
                    }
                else:
                    msg += (
                        f"\n\nYour quoted rate of **${req_amt}/night** exceeds the maximum 20% exception threshold "
                        f"(${max_override}/night) and cannot be reimbursed under policy."
                    )
            return msg, ticket_proposal

        if sec_id == "Section 2.2":
            t_type = slots["travel_type"]
            r = rules[t_type]
            msg = (
                f"Under **{citation}**, the daily meal per diem for **{t_type}** travel is **${r['daily_per_diem_usd']}/day**. "
                f"Itemized receipts are required for any single meal above **${r['receipt_required_above_usd']}** (alcohol/minibar excluded)."
            )
            return msg, None

        if sec_id == "Section 2.3":
            dur = float(slots["flight_duration_hours"])
            band = self._grade_band(slots["employee_grade"])
            bucket = "6_hours_or_more" if dur >= 6.0 else "under_6_hours"
            bucket_rules = rules[bucket]
            if band in bucket_rules:
                cabin = bucket_rules[band]
            elif band in {"L1-L2", "L3-L4"} and "L1-L4" in bucket_rules:
                cabin = bucket_rules["L1-L4"]
            else:
                cabin = "Economy"
            msg = (
                f"Under **{citation}**, for a **{dur:g}-hour** flight in grade band **{band}**, your eligible cabin class is "
                f"**{cabin}** (must be booked at least 14 days in advance)."
            )
            return msg, None

        if sec_id == "Section 3.1":
            tier = slots["plan_tier"]
            r = rules[tier]
            if tier == "employee_only":
                msg = (
                    f"Under **{citation}**, the **Employee-Only** health plan provides **{r['company_coverage_pct']}%** "
                    f"company-paid medical, dental, and vision coverage with a **${r['annual_deductible_usd']}** annual deductible."
                )
            else:
                deps = int(slots.get("dependents", 1))
                if deps > r["max_dependents"]:
                    msg = (
                        f"Under **{citation}**, the **Family Floater** plan covers up to **{r['max_dependents']} dependents** "
                        f"(85% company subsidy, $1,000 deductible). You listed **{deps} dependents**, which exceeds the cap."
                    )
                else:
                    msg = (
                        f"Under **{citation}**, the **Family Floater** plan covers your **{deps} dependent(s)** (max {r['max_dependents']}) "
                        f"with an **{r['company_coverage_pct']}%** premium subsidy and a **${r['annual_deductible_usd']}** family deductible."
                    )
            return msg, None

        if sec_id == "Section 3.2":
            emp_type = slots["employment_type"]
            tenure = int(slots["tenure_months"])
            if emp_type == "Full-Time" and tenure >= 3:
                rem = (
                    self.state.employee_profile["ld_remaining_usd"]
                    if self.state.employee_profile
                    else rules["full_time_confirmed"]["annual_budget_usd"]
                )
                msg = (
                    f"Under **{citation}**, confirmed full-time employees with at least 3 months of service receive a "
                    f"**$1,500/year** L&D stipend (expires Dec 31). Your available balance is **${rem}**."
                )
            else:
                msg = (
                    f"Under **{citation}**, employees on probation/internship or with under 3 months of service "
                    f"(current status: {emp_type}, {tenure} months) are **not eligible** for the $1,500 L&D stipend."
                )
            return msg, None

        if sec_id == "Section 3.3":
            mode = slots["work_mode"]
            r = rules[mode]
            if mode == "On-Site":
                msg = f"Under **{citation}**, full-time **On-Site** employees are not eligible for home office or monthly internet allowances."
            else:
                msg = (
                    f"Under **{citation}**, **{mode}** employees receive a **${r['one_time_setup_usd']}** one-time ergonomic setup "
                    f"reimbursement plus **${r['monthly_internet_usd']}/month** for internet."
                )
            return msg, None

        return f"Under **{citation}**: {section['content']}", None

    def step(self, user_message: str) -> str:
        text = user_message.strip()
        self.state.history.append({"role": "user", "content": text})

        # 1. Check confirmation or Employee ID supply for a pending write action (HR ticket creation)
        if self.state.pending_ticket:
            lower = re.sub(r"[^a-z0-9\s]", "", text.lower()).strip()
            confirm_phrases = ("yes", "confirm", "sure", "please do", "go ahead", "ok", "okay", "proceed", "submit")
            cancel_phrases = ("no", "cancel", "never mind", "nevermind", "stop", "dont", "do not")

            if any(lower == p or lower.startswith(p + " ") or p in lower.split() for p in cancel_phrases):
                self.state.reset_pending_ticket()
                reply = "Understood—I have cancelled the HR ticket request. Let me know if you need anything else."
                self.state.history.append({"role": "assistant", "content": reply})
                return reply

            # Check if user just supplied their Employee ID in response to a confirmation prompt
            emp_match = re.search(r"\b(emp\d{3})\b", lower)
            if emp_match and not self.state.emp_id:
                profile = self.tools.get_employee_profile(emp_match.group(1).upper())
                if not profile:
                    reply = (
                        f"I could not find Employee ID **{emp_match.group(1).upper()}** in our HR records. "
                        f"Please provide a valid Employee ID (e.g., `EMP101`) or say **cancel**."
                    )
                    self.state.history.append({"role": "assistant", "content": reply})
                    return reply
                self.state.emp_id = profile["emp_id"]
                self.state.employee_profile = profile
                lower = "yes"  # Proceed directly to ticket creation now that ID is verified

            if any(lower == p or lower.startswith(p + " ") or p in lower.split() for p in confirm_phrases):
                if not self.state.emp_id:
                    reply = "Please provide your **Employee ID** (e.g., `EMP101`) so I can submit the HR ticket."
                    self.state.history.append({"role": "assistant", "content": reply})
                    return reply
                pending = self.state.pending_ticket
                result = self.tools.create_hr_ticket(
                    emp_id=self.state.emp_id,
                    section_id=pending["section_id"],
                    ticket_type=pending["ticket_type"],
                    details=pending["details"],
                )
                self.state.reset_pending_ticket()
                if result["status"] == "success":
                    t = result["ticket"]
                    reply = (
                        f"Confirmed! I have logged your HR Service Desk ticket under **[Section 4.1: Policy Exceptions & HR Service Desk Tickets]**:\n"
                        f"- **Ticket ID:** `{t['ticket_id']}`\n"
                        f"- **Employee ID:** {t['emp_id']}\n"
                        f"- **Type:** {t['ticket_type']} ({t['section_id']})\n"
                        f"- **Status:** {t['status']} (SLA: 48 business hours)"
                    )
                else:
                    reply = f"Unable to create ticket: {result['message']}"
                self.state.history.append({"role": "assistant", "content": reply})
                return reply

        # 2. Guardrail for out-of-scope queries
        if self._is_out_of_scope(text):
            reply = (
                "I can only assist with ApexNova **HR policies** (Leave, Travel, Benefits, and HR Policy Exception Tickets). "
                "Your request falls outside the Employee Handbook scope."
            )
            self.state.history.append({"role": "assistant", "content": reply})
            return reply

        # 3. Extract entities & auto-hydrate slots from Employee Profile if emp_id is given
        extracted = self._extract_entities(text)
        if "emp_id" in extracted:
            profile = self.tools.get_employee_profile(extracted["emp_id"])
            if not profile:
                reply = (
                    f"I could not find Employee ID **{extracted['emp_id']}** in our HR records. "
                    f"Please verify your Employee ID (e.g., `EMP101`–`EMP108`) or state your grade/role directly."
                )
                self.state.history.append({"role": "assistant", "content": reply})
                return reply
            self.state.emp_id = profile["emp_id"]
            self.state.employee_profile = profile
            profile_defaults = {
                "employee_grade": profile["grade"],
                "tenure_months": int(profile["tenure_months"]),
                "work_mode": profile["work_mode"],
                "employment_type": profile["employment_type"],
            }
            for k, v in profile_defaults.items():
                if k not in extracted:
                    extracted[k] = v

        slot_updates = {k: v for k, v in extracted.items() if k != "emp_id"}
        changed_slots = self.state.update_slots(slot_updates)

        # 4. Determine target handbook section
        # Only treat as a pure follow-up if the user did NOT introduce a new policy topic keyword
        topic_keywords = {
            "annual", "earned", "sick", "medical", "parental", "maternity", "paternity",
            "hotel", "lodging", "meal", "per diem", "flight", "cabin",
            "insurance", "health", "floater", "stipend", "learning", "remote", "hybrid", "ergonomic", "internet"
        }
        has_new_topic_kw = any(kw in text.lower() for kw in topic_keywords)

        is_pure_followup = (
            self.state.active_section_id is not None
            and (bool(slot_updates) or "emp_id" in extracted)
            and len(text.split()) <= 12
            and not has_new_topic_kw
        )

        if is_pure_followup:
            results = self.retriever.retrieve(self.state.active_section_id, top_k=1)
        else:
            results = self.retriever.retrieve(text, top_k=2)

        if not results or results[0]["score"] < 0.08:
            if self.state.active_section_id:
                results = self.retriever.retrieve(self.state.active_section_id, top_k=1)
            else:
                reply = (
                    "I couldn't find a matching clause in the **ApexNova Employee Handbook** for that query. "
                    "Please ask about **Leave** (annual, sick, parental), **Travel** (hotel, meals, flights), "
                    "or **Benefits** (health insurance, L&D stipend, home office allowance)."
                )
                self.state.history.append({"role": "assistant", "content": reply})
                return reply

        top_section = results[0]
        # Clear any pending ticket if user switched to a different handbook section
        if self.state.active_section_id != top_section["section_id"]:
            self.state.reset_pending_ticket()
        self.state.active_section_id = top_section["section_id"]
        self.state.category = top_section["category"]

        # 5. Ambiguity check: verify all required slots for the matched section are present
        required = top_section.get("ambiguous_on", [])
        missing = [s for s in required if s not in self.state.slots or self.state.slots[s] is None]
        self.state.missing_slots = missing

        if missing:
            next_slot = missing[0]
            q_prompt = SLOT_QUESTIONS.get(next_slot, f"Please specify your **{next_slot}**.")
            ack = "Updated your details. " if changed_slots else ""
            reply = (
                f"{ack}To give you the exact policy rule under **[{top_section['section_id']}: {top_section['title']}]**, "
                f"could you clarify one detail?\n\n{q_prompt}"
            )
            self.state.history.append({"role": "assistant", "content": reply})
            return reply

        # 6. All required slots resolved -> evaluate policy and format response
        policy_answer, ticket_proposal = self._evaluate_policy(top_section)
        if ticket_proposal:
            self.state.pending_ticket = ticket_proposal

        prefix = ""
        if changed_slots:
            pretty_changes = ", ".join(f"{k}={self.state.slots[k]}" for k in changed_slots)
            prefix = f"*Updated ({pretty_changes}) — re-checking policy:*\n\n"

        reply = f"{prefix}{policy_answer}"
        self.state.history.append({"role": "assistant", "content": reply})
        return reply