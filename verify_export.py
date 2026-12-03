"""Verify the checksums and internal consistency of an Aegis export."""

import argparse
from pathlib import Path

from export_review import inspect_export


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        finding = inspect_export(args.folder)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(1, f"Export verification failed: {error}\n")
    decision = finding["reviewer_decision"]
    approval = f"review {decision['review_id']}" if "review_id" in decision else "demo approval"
    print(f"Export verified: {finding['id']} | {approval} | files and records agree.")


if __name__ == "__main__":
    main()
