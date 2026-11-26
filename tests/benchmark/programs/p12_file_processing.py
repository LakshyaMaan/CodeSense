"""Safe stream/CSV line processing using io.StringIO fixtures."""

import csv
import io


def summarize_csv_stream(csv_text: str) -> dict[str, float]:
    """Parse name,score rows from a CSV text stream and return averages."""
    reader = csv.DictReader(io.StringIO(csv_text))
    totals: dict[str, list[float]] = {}
    for row in reader:
        name = (row.get("name") or "").strip()
        raw_score = row.get("score")
        if name and raw_score is not None:
            totals.setdefault(name, []).append(float(raw_score))
    return {k: round(sum(v) / len(v), 2) for k, v in totals.items() if v}


if __name__ == "__main__":
    SAMPLE_CSV = "name,score\nAlice,90\nBob,80\nAlice,100\n"
    print(summarize_csv_stream(SAMPLE_CSV))
