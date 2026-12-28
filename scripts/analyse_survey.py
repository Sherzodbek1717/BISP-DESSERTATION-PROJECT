"""Analyse the Google Forms survey export (report: primary research findings).

Usage (from the project folder):
    pip install -r requirements-analysis.txt      (once)
    python scripts/analyse_survey.py responses.csv
    python scripts/analyse_survey.py responses.csv --out survey_results

Download the CSV in Google Forms: Responses → the green Sheets icon → File → Download → .csv.
The script finds each question by keywords in its title, so small wording changes are fine. It keeps
only valid responses (consent given and works with US loads) and writes:
  survey_results/summary.md   counts and percentages for every question, ready for the report
  survey_results/*.png        one chart per question
  survey_results/quotes.md    all free-text answers, to choose anonymised quotes from
Nothing is invented or estimated: every number comes from the file.
"""

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

# (key, keywords that must all appear in the column title, kind, options)
# kind: single = one answer, multi = checkboxes, text = free text, grid = one column per grid row
QUESTIONS = [
    ("consent", ["agree to take part"], "single", ["Yes, I agree", "No"]),
    ("role", ["what is your role"], "single",
     ["Dispatcher (company or independent)", "Owner-operator", "Fleet owner / carrier manager"]),
    ("us_loads", ["work with us trucking loads"], "single", ["Yes", "No"]),
    ("trucks", ["how many trucks"], "single", ["1 truck", "2 to 5 trucks", "6 to 10 trucks", "11 or more trucks"]),
    ("based", ["where are you based"], "single", ["Uzbekistan", "United States", "Other country"]),
    ("experience", ["how long have you been dispatching"], "single",
     ["Less than 1 year", "1 to 2 years", "3 to 5 years", "More than 5 years"]),
    ("load_tools", ["tools do you use to find loads"], "multi",
     ["DAT One", "Truckstop", "123Loadboard", "Emails from brokers", "An AI tool (e.g. Neblo AI, Numeo AI)"]),
    ("records", ["keep records of booked loads"], "multi",
     ["TMS software", "Spreadsheet (Excel / Google Sheets)", "Paper or notebook",
      "Chat apps (Telegram / WhatsApp)", "I don't keep records"]),
    ("driver_updates", ["drivers send you status updates"], "multi",
     ["Telegram", "WhatsApp", "SMS / text", "Phone calls", "A driver app"]),
    ("deadhead", ["empty (deadhead) miles"], "single", ["Always", "Sometimes", "Rarely or never"]),
    ("decide", ["decide if a load is worth"], "single",
     ["I calculate rate per mile in my head", "I use a calculator or spreadsheet", "Software tells me",
      "Experience / feeling"]),
    ("contacts", ["emails or calls to brokers"], "single", ["0 to 10", "11 to 30", "31 to 60", "More than 60"]),
    ("time_sink", ["most time in your working day"], "text", []),
    ("features", ["how useful would each feature be"], "grid", []),
    ("trust_email", ["trust an email written by ai"], "single", ["Yes", "Maybe", "No"]),
    ("ai_calls", ["ai agent phone brokers"], "single", ["Yes", "Only with my approval for each call", "No"]),
    ("pay_now", ["currently pay for dispatch"], "single",
     ["I don't pay for any", "Under $50", "$50–150", "More than $150"]),
    ("pay_max", ["most you would pay"], "single", ["Only if free", "Up to $25", "$25–75", "More than $75"]),
    ("barriers", ["stop you from using a new dispatch tool"], "multi",
     ["Price", "Learning time", "I don't trust AI / automation", "My current tools are enough", "Data privacy"]),
    ("anything_else", ["anything else a tool like this must do"], "text", []),
]
TITLES = {
    "role": "Q2 Role", "trucks": "Q4 Trucks dispatched or owned", "based": "Q5 Where respondents are based",
    "experience": "Q6 Years of dispatching", "load_tools": "Q7 Tools used to find loads",
    "records": "Q8 Where booked loads are recorded", "driver_updates": "Q9 How drivers send updates and POD",
    "deadhead": "Q10 Include deadhead miles when judging a rate?", "decide": "Q11 How loads are judged",
    "contacts": "Q12 Broker emails or calls per day", "features": "Q14 Usefulness of features (mean, 1–5)",
    "trust_email": "Q15 Trust an AI-written email (if checked first)?", "ai_calls": "Q16 Let an AI agent phone brokers?",
    "pay_now": "Q17 Current monthly spend on software", "pay_max": "Q18 Most they would pay per month",
    "barriers": "Q19 What would stop them using a new tool",
}


def norm(text):
    """Lower case, unify dashes, ranges, and spaces: '$25-75' matches '$25–75', and '1–2 years' matches '1 to 2 years'."""
    text = (text or "").replace("–", "-").replace("—", "-").replace("’", "'").lower()
    text = re.sub(r"(\d) ?- ?(\$?\d)", r"\1 to \2", text)
    return re.sub(r"\s+", " ", text).strip()


def find_columns(header):
    found, grid = {}, {}
    for key, words, kind, _ in QUESTIONS:
        for col in header:
            if all(w in norm(col) for w in words):
                if kind == "grid":
                    match = re.search(r"\[(.+)\]\s*$", col)
                    if match:
                        grid[match.group(1).strip()] = col
                else:
                    found.setdefault(key, col)
    return found, grid


def count_single(rows, col, options):
    counts = Counter()
    for row in rows:
        answer = (row.get(col) or "").strip()
        if not answer:
            continue
        label = next((o for o in options if norm(o) == norm(answer)), "Other")
        counts[label] += 1
    return counts


def count_multi(rows, col, options):
    """Checkbox answers are joined by commas, and some options contain commas, so match whole options."""
    counts, answered = Counter(), 0
    for row in rows:
        answer = norm(row.get(col))
        if not answer:
            continue
        answered += 1
        rest = answer
        for option in sorted(options, key=len, reverse=True):
            if norm(option) in rest:
                counts[option] += 1
                rest = rest.replace(norm(option), "")
        if re.sub(r"[ ,]", "", rest):
            counts["Other"] += 1
    return counts, answered


def score(value):
    match = re.match(r"\s*([1-5])", value or "")
    return int(match.group(1)) if match else None


def bar_chart(path, title, labels, values, xlabel, xmax):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    height = 0.45 * len(labels) + 1.2
    fig, ax = plt.subplots(figsize=(8, height))
    ax.barh(labels[::-1], values[::-1], color="#4f46e5")
    ax.set_title(title, fontsize=11, loc="left")
    ax.set_xlabel(xlabel)
    ax.set_xlim(0, xmax)  # fixed full scale, so small differences are not exaggerated
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for i, v in enumerate(values[::-1]):
        ax.text(v, i, f" {v:.1f}" if isinstance(v, float) else f" {v}", va="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_path")
    parser.add_argument("--out", default="survey_results")
    args = parser.parse_args(argv)

    with open(args.csv_path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        header, rows = reader.fieldnames or [], list(reader)
    cols, grid = find_columns(header)
    missing = [k for k, _, kind, _ in QUESTIONS if kind != "grid" and k not in cols]
    if not grid:
        missing.append("features (grid)")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    total = len(rows)
    valid = [r for r in rows
             if norm(r.get(cols.get("consent", ""), "")).startswith("yes")
             and norm(r.get(cols.get("us_loads", ""), "")) == "yes"]
    n = len(valid)
    if n == 0:
        print("No valid responses (consent given and works with US loads).", file=sys.stderr)
        return 1

    md = ["# Survey results", "",
          f"Responses received: {total}. Valid (consented and work with US loads): **{n}**.",
          f"Excluded: {total - n}.", ""]
    if missing:
        md += [f"Questions not found in the file (check their titles): {', '.join(missing)}", ""]

    def pct(k, base):
        return f"{k} ({k * 100 / base:.1f}%)" if base else "0"

    for key, _, kind, options in QUESTIONS:
        if key not in cols or kind in ("text", "grid") or key in ("consent", "us_loads"):
            continue
        if kind == "single":
            counts = count_single(valid, cols[key], options)
            base = sum(counts.values())
        else:
            counts, base = count_multi(valid, cols[key], options)
        labels = [o for o in options if counts[o]] + (["Other"] if counts["Other"] else [])
        md += [f"## {TITLES.get(key, key)}", "", f"Answered by {base}."
               + (" Respondents could tick more than one option, so percentages add up to more than 100%." if kind == "multi" else ""),
               "", "| Answer | Count (%) |", "|---|---|"]
        md += [f"| {label} | {pct(counts[label], base)} |" for label in labels] + [""]
        if labels:
            bar_chart(out / f"{key}.png", TITLES.get(key, key), labels,
                      [round(counts[l] * 100 / base, 1) for l in labels], "% of respondents", 105)
            md += [f"![{TITLES.get(key, key)}]({key}.png)", ""]

    if grid:
        means = []
        for feature, col in grid.items():
            scores = [s for s in (score(r.get(col)) for r in valid) if s is not None]
            if scores:
                means.append((feature, sum(scores) / len(scores), len(scores),
                              sum(s >= 4 for s in scores) * 100 / len(scores)))
        means.sort(key=lambda m: m[1], reverse=True)
        md += [f"## {TITLES['features']}", "", "| Feature | Mean | n | Rated 4 or 5 |", "|---|---|---|---|"]
        md += [f"| {f} | {m:.2f} | {k} | {p:.0f}% |" for f, m, k, p in means] + [""]
        short = [f if len(f) < 60 else f[:57] + "..." for f, *_ in means]
        bar_chart(out / "features.png", TITLES["features"], short, [round(m, 2) for _, m, *_ in means], "Mean (1 = not useful, 5 = very useful)", 5.3)
        md += ["![Feature usefulness](features.png)", ""]

    # Small (1–5 trucks) vs larger fleets on the questions the project argues from
    if "trucks" in cols:
        sizes = [norm(option) for option in next(o for k, _, _, o in QUESTIONS if k == "trucks")]
        small = [r for r in valid if norm(r.get(cols["trucks"])) in sizes[:2]]
        large = [r for r in valid if norm(r.get(cols["trucks"])) in sizes[2:]]
        md += ["## Small (1–5 trucks) vs larger fleets", "",
               f"Small: {len(small)} respondents. Larger: {len(large)} respondents.", ""]
        for key in ("deadhead", "pay_max", "trust_email"):
            if key not in cols:
                continue
            options = next(o for k, _, _, o in QUESTIONS if k == key)
            md += [f"**{TITLES[key]}**", "", "| Answer | Small | Larger |", "|---|---|---|"]
            cs, cl = count_single(small, cols[key], options), count_single(large, cols[key], options)
            for o in options:
                md.append(f"| {o} | {pct(cs[o], len(small))} | {pct(cl[o], len(large))} |")
            md.append("")
        md += ["Groups this small are descriptive only; do not claim a statistically significant difference.", ""]

    quotes = ["# Free-text answers (valid responses only)", "",
              "Choose short quotes for the report and anonymise anything that could identify a person or company.", ""]
    for key, title in (("time_sink", "Q13 What takes the most time"), ("anything_else", "Q20 Anything else a tool must do")):
        if key in cols:
            answers = [r[cols[key]].strip() for r in valid if (r.get(cols[key]) or "").strip()]
            quotes += [f"## {title} ({len(answers)} answers)", ""] + [f"- {a}" for a in answers] + [""]

    (out / "summary.md").write_text("\n".join(md), encoding="utf-8")
    (out / "quotes.md").write_text("\n".join(quotes), encoding="utf-8")
    print(f"{n} valid of {total} responses. Wrote {out / 'summary.md'}, {out / 'quotes.md'} and charts in {out}/")
    if missing:
        print("Not found:", ", ".join(missing), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
