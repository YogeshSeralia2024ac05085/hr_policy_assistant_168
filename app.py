import json
from src.assistant import HRPolicyAssistant


def main():
    print("=" * 68)
    print("  ApexNova HR Policy Assistant (Group 168 - Phase I Implementation)")
    print("  Type 'state' to inspect dialogue state | 'reset' for new session | 'exit' to quit")
    print("=" * 68)

    bot = HRPolicyAssistant()

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting HR Policy Assistant.")
            break

        if not user_input:
            continue
        if user_input.lower() == "exit":
            print("Goodbye!")
            break
        if user_input.lower() == "reset":
            bot = HRPolicyAssistant()
            print("Assistant: Session reset. How can I help with HR policies today?")
            continue
        if user_input.lower() == "state":
            print("\n[Current Dialogue State]")
            print(json.dumps({
                "emp_id": bot.state.emp_id,
                "active_section_id": bot.state.active_section_id,
                "slots": bot.state.slots,
                "missing_slots": bot.state.missing_slots,
                "pending_ticket": bot.state.pending_ticket,
            }, indent=2))
            continue

        response = bot.step(user_input)
        print(f"\nAssistant: {response}")


if __name__ == "__main__":
    main()
