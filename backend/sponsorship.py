"""Conservative text-only heuristic. Not legal advice or a hiring guarantee.
Only run on original employer ad text. Human/structured verification is required
before publishing positive evidence. Conflicting statements default to unknown.
"""
import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Evidence:
    status: str
    excerpt: str | None

PATTERNS = {
    "denied": [
        r"\b(?:no|without)\s+(?:employment\s+|work\s+|visa\s+)?sponsorship\b",
        r"\b(?:visa\s+)?sponsorship\s+(?:is\s+)?(?:not\s+available|not\s+offered|unavailable)\b",
        r"\b(?:will not|cannot|can not|does not|do not|won't)\s+(?:provide\s+|offer\s+|consider\s+)?(?:visa\s+)?sponsor(?:ship)?\b",
        r"\bnot eligible for (?:visa\s+)?sponsorship\b",
        r"\b(?:must be|only)\s+(?:a\s+)?u\.?s\.? citizen\b",
    ],
    "transfer_only": [r"\bH-?1B\s+transfers?\s+only\b", r"\bonly\s+(?:existing\s+)?H-?1B\s+transfers?\b"],
    "conditional": [r"\bwill consider sponsoring\b", r"\bmay (?:provide visa sponsorship|sponsor(?:\s+visas?)?)\b", r"\bvisa sponsorship\s+(?:may be available|is considered case.by.case)\b"],
    "offered": [r"\bvisa sponsorship is available for this (?:position|role)\b", r"\bthis (?:position|role) is eligible for visa sponsorship\b", r"\bvisa sponsorship\s*:\s*(?:yes|available)\b",r"\bwill sponsor (?:employment visas?|work visas?|H-?1B)\b"],
}

def classify(text: str) -> Evidence:
    matches = {}
    for status, patterns in PATTERNS.items():
        for pattern in patterns:
            m = re.search(pattern, text, re.I)
            if m:
                matches[status] = m.group(0)
                break
    if "denied" in matches:
        return Evidence("denied", matches["denied"]) if len(matches) == 1 else Evidence("unknown", None)
    for status in ("transfer_only", "conditional", "offered"):
        if status in matches:
            return Evidence(status, matches[status])
    return Evidence("unknown", None)
