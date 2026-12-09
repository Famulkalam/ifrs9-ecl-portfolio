"""Render the README graphics from fictional engine outputs; no extra libraries."""

import argparse
from html import escape
from pathlib import Path

from src.synthetic_demo import run_demo

NAVY = "#10253c"
TEAL = "#287f85"
SLATE = "#527a9b"
AMBER = "#b48436"
RED = "#ad5252"
MUTED = "#526579"
LINE = "#dbe4eb"
BG = "#f4f7fa"
WHITE = "#ffffff"


def text(x, y, value, size=18, color=NAVY, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def rect(x, y, w, h, fill=WHITE, radius=12, stroke="none"):
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
        f'rx="{radius}" fill="{fill}" stroke="{stroke}"/>'
    )


def rule(x1, y1, x2, y2, color=LINE):
    return f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" fill="none"/>'


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f"<title>{escape(title)}</title>\n"
        '<g font-family="Arial, Helvetica, sans-serif">\n'
        + "\n".join(body)
        + "\n</g>\n</svg>\n"
    )


def usd(value):
    return f"${value:,.2f}"


def overview(summary, tables):
    scope = tables["synthetic_scope.csv"]
    totals = scope.groupby("stage_central").sum(numeric_only=True)
    scenarios = [
        ("Upside", 0.30, SLATE),
        ("Baseline", 0.40, SLATE),
        ("Weighted", 1, TEAL),
        ("Downside", 0.30, RED),
    ]
    body = [
        rect(0, 0, 1100, 620, BG, 18),
        rect(0, 0, 1100, 105, NAVY, 18),
        rect(0, 80, 1100, 25, NAVY, 0),
    ]
    body += [
        text(32, 36, "CREDIT RISK  /  SYNTHETIC DEMONSTRATION", 15, "#b9dce2", 700),
        text(32, 77, "Expected credit loss | Portfolio overview", 31, WHITE, 700),
    ]
    tiles = [
        (
            "OUTSTANDING PRINCIPAL",
            f"${summary['principal_usd']:,.0f}",
            "8 fictional loans",
        ),
        ("WEIGHTED ECL", usd(summary["ecl_usd"]), "Three economic scenarios"),
        (
            "PRINCIPAL COVERAGE",
            f"{summary['coverage_pct']:.2f}%",
            "Illustrative, not representative",
        ),
        (
            "NUMERICAL CHALLENGE",
            str(summary["records"] * summary["financial_fields_reconstructed"]),
            "Separate financial comparisons",
        ),
    ]
    for i, (label, val, sub) in enumerate(tiles):
        x = 28 + 264 * i
        body += [
            rect(x, 126, 252, 105, WHITE, 12, LINE),
            text(x + 14, 151, label, 12, MUTED, 700),
            text(x + 14, 187, val, 28, TEAL if i == 1 else NAVY, 700),
            text(x + 14, 212, sub, 12, MUTED),
        ]
    body += [
        rect(28, 251, 520, 315, WHITE, 12, LINE),
        rect(562, 251, 510, 315, WHITE, 12, LINE),
        text(48, 286, "Scenario impairment", 22, NAVY, 700),
        text(
            48, 307, "USD  |  weights shown for three constituent scenarios", 12, MUTED
        ),
    ]
    for i, (label, weight, color) in enumerate(scenarios):
        val = float(scope[f"{label.lower()}__total"].sum())
        y = 338 + 52 * i
        body += [
            text(
                48,
                y + 15,
                label if label == "Weighted" else f"{label}  {weight:.0%}",
                15,
                NAVY,
                700 if label == "Weighted" else 400,
            ),
            rect(184, y, 217, 20, BG, 4),
            rect(184, y, round(217 * val / 16000, 2), 20, color, 4),
            text(526, y + 15, usd(val), 14, color, 700, "end"),
        ]
    body += [
        text(582, 286, "Impairment by stage", 22, NAVY, 700),
        text(582, 307, "ECL contribution and principal-based coverage", 12, MUTED),
        text(582, 340, "Stage", 13, MUTED, 700),
        text(861, 340, "ECL (USD)", 13, MUTED, 700, "end"),
        text(1050, 340, "Coverage", 13, MUTED, 700, "end"),
    ]
    for i, (stage, row) in enumerate(totals.iterrows()):
        y = 367 + 60 * i
        val = float(row.weighted__total)
        coverage = val / (float(row.principal_cents) / 100) * 100
        color = [SLATE, AMBER, RED][i]
        body += [
            rect(582, y - 15, 5, 36, color, 2),
            text(598, y, f"Stage {stage}", 17, NAVY, 700),
            text(
                598,
                y + 18,
                f"{int(row.records)} loan{'s' if int(row.records) != 1 else ''}",
                12,
                MUTED,
            ),
            text(861, y, usd(val), 17, NAVY, 700, "end"),
            text(1050, y, f"{coverage:.2f}%", 17, color, 700, "end"),
            rule(582, y + 30, 1050, y + 30),
        ]
    body += [
        text(
            32,
            599,
            "HAND-AUTHORED FICTIONAL INPUTS  •  22 specifications  •  Principal-only measurement  •  Not for accounting use",
            13,
            MUTED,
            700,
        )
    ]
    return svg(1100, 620, "Synthetic portfolio ECL dashboard", body)


def architecture():
    body = [
        rect(0, 0, 1100, 360, BG, 18),
        text(28, 38, "Calculation architecture", 26, NAVY, 700),
        text(
            28,
            60,
            "Separate numerical implementations share inputs and stage assignments.",
            15,
            MUTED,
        ),
    ]

    def node(x, y, w, h, title, sub, color=NAVY):
        body.extend(
            [
                rect(x, y, w, h, WHITE, 10, LINE),
                rect(x, y, 5, h, color, 2),
                text(x + 15, y + 26, title, 17, color, 700),
                text(x + 15, y + 48, sub, 13, MUTED),
            ]
        )

    def arrow(x, y, X, Y):
        body.append(
            f'<path d="M{x} {y} L{X} {Y}" stroke="{SLATE}" stroke-width="2" fill="none" marker-end="url(#arrow)"/>'
        )

    body += [
        f'<defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 Z" fill="{SLATE}"/></marker></defs>'
    ]
    node(28, 142, 178, 72, "Fictional cases", "Loans, logits, rules")
    for i, (title, sub) in enumerate(
        [
            ("PD", "Competing events"),
            ("SICR", "Stage policy"),
            ("EAD", "Principal projection"),
            ("LGD", "Recovery PV"),
        ]
    ):
        node(249, 82 + i * 63, 188, 58, title, sub)
        body.append(
            f'<path d="M206 178 H226 V{111 + i * 63} H249" stroke="{SLATE}" fill="none" marker-end="url(#arrow)"/>'
        )
        body.append(
            f'<path d="M437 {111 + i * 63} H459 V141 H481" stroke="{SLATE}" fill="none" marker-end="url(#arrow)"/>'
        )
    node(481, 105, 271, 72, "Integrated ECL", "Weighted loss + sensitivities", TEAL)
    node(
        481, 242, 271, 72, "Separate reconstruction", "Direct cash-shortfall PV", SLATE
    )
    body.append(
        f'<path d="M117 214 V331 H463 V278 H481" stroke="{SLATE}" fill="none" marker-end="url(#arrow)"/>'
    )
    node(
        803, 152, 269, 82, "Reconcile & challenge", "40 financial fields per loan", TEAL
    )
    arrow(752, 141, 803, 174)
    arrow(752, 278, 803, 212)
    return svg(1100, 360, "Financial calculation architecture", body)


def sensitivity(summary, tables):
    values = tables["synthetic_sensitivity.csv"].groupby("variant").ecl_usd.sum()
    central = summary["ecl_usd"]
    labels = {
        "policy_combined_conservative": "Conservative staging",
        "policy_late_bucket_stage3": "Late bucket as Stage 3",
        "fico_rescore": "Latest-score substitution",
        "constant_ead": "Constant principal",
        "recast": "Recast payments",
        "terminal_zero": "Zero terminal loss",
        "maturity_zero": "Zero maturity loss",
        "after_payment": "After-payment EAD",
        "adverse_weights": "Adverse scenario weights",
        "recovery_delay_24": "24-month recovery delay",
        "recovery_delay_0": "Immediate recovery",
        "scheduled_lgd": "Alternative recovery rate",
    }
    ranked = sorted(labels, key=lambda k: (-round(float(values[k] - central), 2), k))
    body = [
        rect(0, 0, 1100, 670, BG, 18),
        text(30, 41, "What changes the synthetic ECL?", 28, NAVY, 700),
        text(
            30,
            66,
            f"Selected alternatives  |  Central: {usd(central)}  |  Change in USD",
            15,
            MUTED,
        ),
    ]
    zero = 420
    scale = 0.042
    for tick in [-2000, 0, 2000, 4000, 6000, 8000, 10000, 12000]:
        x = zero + tick * scale
        body += [
            rule(x, 92, x, 602, SLATE if tick == 0 else LINE),
            text(x, 622, f"{tick:+,}" if tick else "0", 13, MUTED, 400, "middle"),
        ]
    for i, k in enumerate(ranked):
        val = float(values[k] - central)
        y = 105 + i * 41
        body += [
            text(30, y + 17, labels[k], 16, NAVY),
            rect(
                round(zero + min(0, val) * scale, 2),
                y,
                round(abs(val) * scale, 2),
                22,
                RED if val > 0 else TEAL,
                4,
            ),
            text(1070, y + 17, f"{val:+,.2f}", 16, NAVY, 700, "end"),
        ]
    body += [
        text(
            30,
            650,
            "Hypothetical alternatives, not additive effects, forecasts or confidence intervals.",
            14,
            MUTED,
        )
    ]
    return svg(1100, 670, "Selected synthetic ECL sensitivity results", body)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Verify committed graphics without writing"
    )
    args = parser.parse_args()
    summary, tables = run_demo()
    files = {
        "portfolio-overview.svg": overview(summary, tables),
        "architecture.svg": architecture(),
        "sensitivity.svg": sensitivity(summary, tables),
    }
    directory = Path(__file__).resolve().parents[1] / "docs/assets"
    if not args.check:
        directory.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = directory / name
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"Visual mismatch: {name}")
        else:
            path.write_text(content, encoding="utf-8")
        print(f"PASS: {name}")


if __name__ == "__main__":
    main()
