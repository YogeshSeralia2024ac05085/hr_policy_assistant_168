# HR Policy Assistant (Group 168 — Phase I)

Task-oriented conversational AI assistant for **ApexNova Technologies** answering Leave, Travel, and Benefits questions grounded in the Employee Handbook with exact section citations, multi-turn state tracking, ambiguity clarification, and mock HR ticket creation.

## Repository Structure
- `data/employee_handbook.json`: Structured employee handbook (Sections 1.1–4.1) with ambiguity triggers.
- `data/employee_profiles.csv`: Synthetic employee records (`EMP101`–`EMP108`).
- `data/hr_tickets.json`: Mock HR Service Desk ticket store.
- `src/retriever.py`: Hybrid TF-IDF + keyword/section retriever (`PolicyRetriever`).
- `src/state_manager.py`: Multi-turn dialogue state & correction tracker (`ConversationState`).
- `src/tools.py`: Employee directory lookup and HR exception ticket writer (`HRBackendTools`).
- `src/assistant.py`: Core conversation orchestrator (`HRPolicyAssistant`).
- `app.py`: Interactive CLI chat interface with live state inspection.
- `tests/test_scenarios.py`: Automated test suite covering 5 core scenarios and 2 negative/edge cases.

## Setup & Execution
```bash
pip install -r requirements.txt
python app.py
```

## Run Automated Tests
```bash
python -m unittest discover -s tests -v
```
