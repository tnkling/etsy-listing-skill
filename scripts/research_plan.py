"""Decide whether to make the next eRank lookup. No network, account or storage."""
import argparse
import json


def plan(mode="standard", *, remaining=None, unlimited=False, used=0, cap=None,
         allow_last=False):
    """Use current daily remaining and task usage. An explicit cap replaces the default."""
    if mode not in ("standard", "refresh", "deep", "offline", "covered", "unavailable"):
        raise ValueError("Unknown research mode")
    for value in (remaining, cap, used):
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError("Expected nonnegative integer counts")
    if used is None or (unlimited and remaining is not None):
        raise ValueError("Check the task count and account limit")
    if mode in ("offline", "covered", "unavailable"):
        return {"action": "continue", "reason": mode}
    if cap is None:
        cap = 3 if mode == "deep" else 1
    if used >= cap:
        return {"action": "continue", "reason": "task cap reached"}
    if not unlimited:
        if remaining is None:
            return {"action": "continue", "reason": "unknown allowance"}
        if remaining == 0:
            return {"action": "continue", "reason": "daily allowance exhausted"}
        if remaining == 1 and not allow_last:
            return {"action": "ask", "reason": "last daily search"}
    return {"action": "search", "reason": "within budget"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("standard", "refresh", "deep", "offline", "covered", "unavailable"))
    allowance = parser.add_mutually_exclusive_group()
    allowance.add_argument("--remaining", type=int, help="Current daily searches left")
    allowance.add_argument("--unlimited", action="store_true")
    parser.add_argument("--used", type=int, default=0, help="New searches already made in this task")
    parser.add_argument("--cap", type=int, help="Optional explicit task limit")
    parser.add_argument("--allow-last", action="store_true", help="Seller explicitly approved final search")
    try:
        print(json.dumps(plan(**vars(parser.parse_args()))))
    except ValueError as exc:
        parser.error(str(exc))
