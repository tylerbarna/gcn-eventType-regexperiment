"""
event_type_regex.py
-------------------
Python equivalent of event_type_regex.ts.

Each entry in ``subject_matchers`` is a 3-tuple:
    (pattern, event_type, normalizer)

where
    pattern    : compiled ``re.Pattern`` identifying a known GCN event type
    event_type : short human-readable category label (e.g. "GRB", "GW")
    normalizer : callable(re.Match) -> str  returning a canonical event ID

``parse_event_from_subject(subject)`` mirrors the TypeScript helper of the
same name; it tries a start-anchored match first, then falls back to a
full-string search.

``explain_regex(pattern_str, flags)`` uses Python's built-in ``re._parser``
(via the stdlib ``re`` module internals) to generate a human-readable
plain-English description of a regex pattern without any LLM assistance.
"""

import re
import warnings
from typing import Callable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Programmatic regex explainer (uses Python stdlib – no LLM)
# ---------------------------------------------------------------------------

# sre_parse / sre_constants are deprecated in 3.11+ but still available;
# the private re._parser / re._constants aliases remain stable.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import sre_constants
    import sre_parse


def _explain_category(cat: int) -> str:
    mapping = {
        sre_constants.CATEGORY_DIGIT: "digit (0-9)",
        sre_constants.CATEGORY_NOT_DIGIT: "non-digit",
        sre_constants.CATEGORY_SPACE: "whitespace",
        sre_constants.CATEGORY_NOT_SPACE: "non-whitespace",
        sre_constants.CATEGORY_WORD: "word character",
        sre_constants.CATEGORY_NOT_WORD: "non-word character",
    }
    return mapping.get(cat, f"category({cat})")


def _explain_char_class(args) -> str:
    parts: List[str] = []
    negate = False
    for op, arg in args:
        if op == sre_constants.NEGATE:
            negate = True
        elif op == sre_constants.LITERAL:
            ch = chr(arg)
            parts.append("space" if ch == " " else f"'{ch}'")
        elif op == sre_constants.RANGE:
            lo, hi = arg
            parts.append(f"'{chr(lo)}'–'{chr(hi)}'")
        elif op == sre_constants.CATEGORY:
            parts.append(_explain_category(arg))
    items = "/".join(parts)
    return f"any character except ({items})" if negate else f"one of ({items})"


def _collect_literals(tokens, start: int) -> Tuple[str, int]:
    """Merge consecutive LITERAL tokens into a single string."""
    chars: List[str] = []
    i = start
    while i < len(tokens) and tokens[i][0] == sre_constants.LITERAL:
        chars.append(chr(tokens[i][1]))
        i += 1
    return "".join(chars), i


def _explain_tokens(tokens) -> str:
    parts: List[str] = []
    tok_list = list(tokens)
    i = 0
    while i < len(tok_list):
        op, arg = tok_list[i]

        if op == sre_constants.LITERAL:
            s, i = _collect_literals(tok_list, i)
            parts.append(f'"{s}"')
            continue

        elif op == sre_constants.NOT_LITERAL:
            parts.append(f"any character except '{chr(arg)}'")

        elif op == sre_constants.AT:
            labels = {
                sre_constants.AT_BEGINNING: "start of string",
                sre_constants.AT_END: "end of string",
                sre_constants.AT_WORD_BOUNDARY: "word boundary",
            }
            parts.append(labels.get(arg, f"position({arg})"))

        elif op == sre_constants.IN:
            parts.append(_explain_char_class(arg))

        elif op == sre_constants.ANY:
            parts.append("any character")

        elif op in (sre_constants.MAX_REPEAT, sre_constants.MIN_REPEAT):
            min_c, max_c, sub = arg
            sub_desc = _explain_tokens(sub)
            greedy_note = "" if op == sre_constants.MAX_REPEAT else " (non-greedy)"
            if min_c == 0 and max_c == sre_constants.MAXREPEAT:
                q = "zero or more"
            elif min_c == 1 and max_c == sre_constants.MAXREPEAT:
                q = "one or more"
            elif min_c == 0 and max_c == 1:
                q = "optionally"
            elif min_c == max_c:
                q = f"exactly {min_c}"
            else:
                max_str = (
                    "any number of"
                    if max_c == sre_constants.MAXREPEAT
                    else str(max_c)
                )
                q = f"{min_c} to {max_str}"
            parts.append(f"{q}{greedy_note} [{sub_desc}]")

        elif op == sre_constants.SUBPATTERN:
            group_id, _add, _del, sub = arg
            sub_desc = _explain_tokens(sub)
            # Non-capturing groups (group_id is None) are inlined
            parts.append(sub_desc if group_id is None else f"capture({sub_desc})")

        elif op == sre_constants.BRANCH:
            alts = [_explain_tokens(alt) for alt in arg[1]]
            parts.append("(" + " | ".join(alts) + ")")

        elif op == sre_constants.GROUPREF:
            parts.append(f"same as group {arg}")

        i += 1

    return ", then ".join(parts)


def explain_regex(pattern_str: str, flags: int = 0) -> str:
    """
    Return a plain-English description of *pattern_str* generated entirely
    from the regex AST produced by Python's standard-library ``re`` module.
    No LLM or external service is used.
    """
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            parsed = sre_parse.parse(pattern_str, flags)
        desc = _explain_tokens(parsed)
        # Prepend case-insensitivity note when relevant
        if flags & re.IGNORECASE:
            desc = "(case-insensitive) " + desc
        return desc
    except Exception:
        return f"Pattern: {pattern_str!r}"


# ---------------------------------------------------------------------------
# Subject matchers  –  mirrors subjectMatchers in event_type_regex.ts
# ---------------------------------------------------------------------------
# Each entry: (compiled pattern, event_type label, normalizer callable)

SubjectMatcher = Tuple[re.Pattern, str, Callable[[re.Match], str]]

subject_matchers: List[SubjectMatcher] = [
    (
        re.compile(r"GRB[.\s_-]*(\d{6}(?:[a-z]|\.[0-9]+)?)", re.IGNORECASE),
        "GRB",
        lambda m: f"GRB {m.group(1).upper()}",
    ),
    # SGR Swift must be tested before the plain SGR pattern
    (
        re.compile(
            r"SGR[.\s_-]*Swift[.\s_-]*(J*\d{4}\.?\d*[+-]\d{4})", re.IGNORECASE
        ),
        "SGR Swift",
        lambda m: f"SGR Swift {m.group(1).upper()}",
    ),
    (
        re.compile(r"SGR[.\s_-]*(J*\d{4}\.?\d*[+-]\d{4})", re.IGNORECASE),
        "SGR",
        lambda m: f"SGR {m.group(1).upper()}",
    ),
    # IceCube-Cascade must be tested before plain IceCube
    (
        re.compile(
            r"IceCube[.\s_-]*Cascade[.\s_-]*(\d{6}[a-z])", re.IGNORECASE
        ),
        "IceCube-Cascade",
        lambda m: f"IceCube-Cascade {m.group(1).upper()}",
    ),
    (
        re.compile(r"IceCube[.\s_-]*(\d{6}[a-z])", re.IGNORECASE),
        "IceCube",
        lambda m: f"IceCube-{m.group(1).upper()}",
    ),
    (
        re.compile(r"ZTF[.\s_-]*(\d{2}[a-z]*)", re.IGNORECASE),
        "ZTF",
        lambda m: f"ZTF{m.group(1).lower()}",
    ),
    (
        re.compile(r"HAWC[.\s_-]*(\d{6}A)", re.IGNORECASE),
        "HAWC",
        lambda m: f"HAWC-{m.group(1).upper()}",
    ),
    (
        re.compile(
            r"((?:LIGO|Virgo|KAGRA)(?:[/-](?:LIGO|Virgo|KAGRA))*)[-_ \s]?(S|G|GW)(\d{5,}[a-z]*)",
            re.IGNORECASE,
        ),
        "GW",
        lambda m: (
            f"{m.group(1).upper().replace('VIRGO', 'Virgo')} "
            f"{m.group(2).upper()}{m.group(3).lower()}"
        ),
    ),
    (
        re.compile(r"ANTARES[.\s_-]*(\d{6}[a-z])", re.IGNORECASE),
        "ANTARES",
        lambda m: f"ANTARES {m.group(1)}".upper(),
    ),
    (
        re.compile(
            r"Baksan\sNeutrino\sObservatory\sAlert[.\s_-]*(\d{6}.\d{2})",
            re.IGNORECASE,
        ),
        "Baksan Neutrino Observatory Alert",
        lambda m: f"Baksan Neutrino Observatory Alert {m.group(1)}",
    ),
    (
        re.compile(r"EP[.\s_-]*(\d{6}[a-z])", re.IGNORECASE),
        "EP",
        lambda m: f"EP{m.group(1).lower()}",
    ),
    (
        re.compile(r"SN[.\s_-]*(\d{4}[a-z]*)", re.IGNORECASE),
        "SN",
        lambda m: (
            f"SN {m.group(1).upper()}"
            if len(m.group(1)) == 5
            else f"SN {m.group(1).lower()}"
        ),
    ),
    (
        re.compile(r"GW[.\s_-]*(\d{6})", re.IGNORECASE),
        "GW",
        lambda m: f"GW{m.group(1)}",
    ),
    (
        re.compile(r"FRB[.\s_-]*(\d{8}[a-z]|\d{6}[a-z]?)", re.IGNORECASE),
        "FRB",
        lambda m: f"FRB {m.group(1)}".upper(),
    ),
    (
        re.compile(r"sb[.\s_-]*(\d{8})", re.IGNORECASE),
        "sb",
        lambda m: f"sb{m.group(1)}",
    ),
    (
        re.compile(r"XRF[.\s_-]*(\d{6}[a-z]?)", re.IGNORECASE),
        "XRF",
        lambda m: f"XRF {m.group(1).upper()}",
    ),
    (
        re.compile(r"AT[.\s_-]*(\d{4}[a-z]*)", re.IGNORECASE),
        "AT",
        lambda m: f"AT{m.group(1).lower()}",
    ),
]


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def parse_event_from_subject(value: str) -> Optional[str]:
    """
    Parse a canonical event ID from a GCN circular subject line.

    Mirrors the TypeScript ``parseEventFromSubject`` function: tries a
    start-anchored match first, then falls back to a full-string search.

    Returns the normalised event ID (e.g. ``"GRB 210731A"``), or *None*
    if no known event type is found.
    """
    # First pass: match from the beginning of the subject
    for pattern, _event_type, normalize in subject_matchers:
        start_pattern = re.compile(
            f"^{pattern.pattern}", pattern.flags
        )
        m = start_pattern.match(value)
        if m:
            return normalize(m)

    # Second pass: match anywhere in the subject
    for pattern, _event_type, normalize in subject_matchers:
        m = pattern.search(value)
        if m:
            return normalize(m)

    return None


def get_event_type_from_subject(value: str) -> Optional[str]:
    """
    Return the event-type label (e.g. ``"GRB"``, ``"GW"``) for a subject
    line, or *None* if no known event type is detected.
    """
    for pattern, event_type, _ in subject_matchers:
        if pattern.search(value):
            return event_type
    return "Other"