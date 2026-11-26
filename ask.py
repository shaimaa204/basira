"""Ask Basira a question from the terminal.

    python ask.py "What are the top 5 categories by revenue?"
    python ask.py            (interactive mode)
"""
import sys

from basira.agents.analyst import ask

# Make Arabic print correctly in the Windows terminal
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def show(question: str) -> None:
    result = ask(question)
    print("\n--- SQL " + "-" * 50)
    print(result.sql)
    if result.errors:
        print(f"\n(fixed {len(result.errors)} error(s) on the way)")
    if result.ok:
        print("\n--- Data " + "-" * 49)
        print(result.data.head(10).to_string(index=False))
    print("\n--- Answer " + "-" * 47)
    print(result.answer)
    print()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
    else:
        print("Basira — type a question (or 'exit')")
        while True:
            q = input("\n> ").strip()
            if q.lower() in ("exit", "quit", ""):
                break
            show(q)
