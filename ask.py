"""Ask Basira a question from the terminal.

    python ask.py "What are the top 5 categories by revenue?"
    python ask.py            (interactive mode)
    python ask.py --trace "..."   (show every agent step)
    python ask.py --insights      (opening briefing: the most important findings)
    python ask.py --insights ar   (the same, in Arabic)
"""
import sys

from basira.graph import run

# Make Arabic print correctly in the Windows terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def show(question: str, trace: bool) -> None:
    state = run(question)
    if trace:
        print("\n--- Agent steps " + "-" * 42)
        for step in state.get("trace", []):
            print("  " + step)
    if state.get("sql"):
        print("\n--- SQL " + "-" * 50)
        print(state["sql"])
    elif state.get("method") and trace:
        print("\n--- Method " + "-" * 47)
        print(state["method"])
        for f in state.get("facts", []):
            print("  - " + f)
    data = state.get("data")
    if data is not None:
        print("\n--- Data " + "-" * 49)
        print(data.head(10).to_string(index=False))
    print("\n--- Answer " + "-" * 47)
    print(state.get("answer", ""))
    if state.get("ungrounded"):
        print(f"\n[warning] numbers not found in the data: {state['ungrounded']}")
    print(f"\n({state['meta']['seconds']}s)")


if __name__ == "__main__":
    args = sys.argv[1:]
    trace = "--trace" in args
    args = [a for a in args if a != "--trace"]
    if args and args[0] == "--insights":
        ar = len(args) > 1 and args[1] == "ar"
        show("شو أهم الملاحظات عن المتجر؟" if ar else "Give me an overview: what should I know about the store?", trace)
    elif args:
        show(" ".join(args), trace)
    else:
        print("Basira — type a question (or 'exit')")
        while True:
            q = input("\n> ").strip()
            if q.lower() in ("exit", "quit", ""):
                break
            show(q, trace=True)
