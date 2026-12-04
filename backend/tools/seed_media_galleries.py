"""Retired gallery seeder retained as a safe compatibility stub.

TrackSide no longer imports or serves driver/team/circuit photo galleries.
This command intentionally performs no Firebase Storage or Firestore writes.
"""
import argparse


def main() -> int:
    parser = argparse.ArgumentParser(description="Gallery imports have been retired from TrackSide.")
    parser.add_argument("--apply", action="store_true", help="Deprecated; no writes are performed.")
    parser.parse_args()
    print("Gallery seeding is disabled.")
    print("TrackSide profile pages use one primary image only; gallery fields are filtered by the API.")
    print("No Firebase Storage uploads or Firestore writes were performed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
