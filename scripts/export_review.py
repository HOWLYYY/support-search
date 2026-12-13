"""Rewrite data/review.md from data/queries.json."""

from support_search.review_doc import ROOT, render

OUT = ROOT / "data" / "review.md"


def main() -> None:
    text = render()
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
