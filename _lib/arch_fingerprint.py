"""Stable fingerprint of an ADR id set (ADR-0066 Decision 3).

One definition point shared by the writer (``write_arch_handoff.py``, which
stamps the handoff) and the consumer (``arch_quality_gate.py``, which compares
its own ADR set against the stamp). Two trees holding the same ADR set must
produce the same value regardless of file enumeration order, so the ids are
deduplicated and sorted before hashing; the empty set therefore also has a
stable value (``{"ids": []}``).
"""

import hashlib
import json


def adr_fingerprint(completed_adr_ids) -> str:
    """Return a 16-hex-char hash of the deduplicated, sorted ADR id set."""
    payload = json.dumps(
        {"ids": sorted({str(i) for i in completed_adr_ids})},
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
