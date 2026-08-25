#!/usr/bin/env python3
import argparse
from datetime import datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Record a correction without changing runtime behavior.")
    parser.add_argument("--correct", required=True)
    args = parser.parse_args()
    path = Path(__file__).resolve().parents[1] / ".corrections.log"
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"{datetime.now().astimezone().isoformat(timespec='seconds')}\t{args.correct.strip()}\n")
    print(path)


if __name__ == "__main__":
    main()
