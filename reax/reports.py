"""Generate Markdown from actual inventory and matched experiment receipts."""
from .datasets import catalog
from .store import runs


def plain(value):
    return str(value).replace("\n", " ").replace("\r", " ").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")


def percent(value):
    return "—" if value is None else f"{100 * value:.1f}%"


def report(suite=None):
    rows = [run for run in runs() if not suite or run["suite"] == suite]
    lines = ["# REAX Lab technical report", "", "## Reference inventory", "",
             "| Reference | Version | Format | Architecture | SHA-256 |", "|---|---|---|---|---|"]
    for row in catalog():
        lines.append(f"| {row['name']} | {row['version']} | {row['format']} | {row['architecture']} | {row['sha256']} |")
    lines.extend(["", "## Experiments", ""])
    if not rows:
        lines.append("No experiment receipts recorded.")
    for key in sorted({(row["suite"], row["packet_sha256"], row["scorer"]) for row in rows}):
        lines += [f"### {key[0]}", "", f"Packet digest `{key[1]}` · Scorer `{key[2]}`", "",
                  "| Agent | Model | Configuration | Accuracy | Coverage | Grounded precision | Unsupported claim rate | Receipt |",
                  "|---|---|---|---:|---:|---:|---:|---|"]
        for row in rows:
            if (row["suite"], row["packet_sha256"], row["scorer"]) == key:
                metrics = row["metrics"]
                columns = [plain(row[field]) for field in ("agent", "model", "configuration")]
                columns += [percent(metrics[field]) for field in ("accuracy", "coverage", "grounded_precision", "unsupported_claim_rate")]
                lines.append("| " + " | ".join(columns + [row["id"]]) + " |")
        lines.append("")
    lines.append("Unsupported claim rate counts wrong or ungrounded attempted claims. It is a benchmark proxy, not a measure of intent.")
    return "\n".join(lines) + "\n"
