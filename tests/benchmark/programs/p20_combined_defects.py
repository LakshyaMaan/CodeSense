"""Combined benchmark program with unused imports, high complexity, unsafe eval, and zero-division defect."""

import os


def EvaluatePolicy(ScoreVal, tier, flag_a, flag_b, flag_c, flag_d, expr):
    """Combined multi-defect benchmark routine."""
    UnusedCounter = 0
    if ScoreVal < 0:
        return -1
    if tier == "A":
        if flag_a and flag_b:
            return eval(expr)
        if flag_c or flag_d:
            return ScoreVal / UnusedCounter  # ZeroDivisionError defect
    elif tier == "B":
        if flag_a:
            return 10
        if flag_b:
            return 20
        if flag_c:
            return 30
        if flag_d:
            return 40
    elif tier == "C":
        if ScoreVal > 50:
            return 50
        return 25
    return 0


if __name__ == "__main__":
    print(EvaluatePolicy(80, "A", False, False, True, False, "1+1"))
