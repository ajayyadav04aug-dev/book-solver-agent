"""Turn results into a readable Markdown report."""


def to_markdown(results):
    lines = ["# Practice question solutions", "",
             "> AI generated. Verify answers before relying on them.", ""]
    for r in results:
        q = r["question"]
        lines += [f"## Page {q['page']}, question {q['number']}", "", q["text"], ""]
        if "error" in r:
            lines += [f"**Could not solve:** {r['error']}", ""]
            continue
        s = r["solution"]
        basis = "from online sources" if s["difficulty_basis"] == "online_source" \
            else "AI estimate, no online source"
        check = s["check"]
        status = "Passed second AI check" if check["verdict"] == "agree" else \
            f"NEEDS REVIEW ({check['verdict']}): {check['comment']} " \
            f"Checker's answer: {check['own_answer']}"
        lines += [f"**Topic:** {s['topic']}  ",
                  f"**Difficulty:** {s['difficulty']} ({basis}). {s['difficulty_reason']}  ",
                  f"**Status:** {status}", ""]
        lines += [f"{n}. {step}" for n, step in enumerate(s["steps"], 1)]
        lines += ["", f"**Answer:** {s['final_answer']}", ""]
        lines += [f"- {u}" for u in s["sources"]] + [""]
    return "\n".join(lines)
