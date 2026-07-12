"""
A/B Testing Service — lightweight experiment harness.
======================================================
Two moving parts, no external dependencies:

    1. Variant assignment — deterministic, sticky per visitor.
       The same visitor always sees the same variant for a given
       experiment, so results stay coherent across page loads.

    2. Event hook — record exposures and conversions to a CSV store
       so experiments can be measured (``results()``).

The assignment is a pure function of ``(visitor_id, experiment_key)``,
which means no server-side state is required to keep a visitor on the
same variant — it can be recomputed anywhere, any time.
"""

import hashlib
import json

from services.schemas import ab_events_store


# Event types recorded by the harness.
EVENT_EXPOSURE = "exposure"
EVENT_CONVERSION = "conversion"


class ABService:
    """Deterministic variant assignment plus a conversion event hook."""

    # ── Variant assignment ──

    @staticmethod
    def _bucket(visitor_id: str, experiment_key: str) -> float:
        """Map a (visitor, experiment) pair to a stable float in [0, 1).

        Uses MD5 (for stable distribution, not security) so the result is
        identical across processes and restarts.
        """
        seed = f"{visitor_id}:{experiment_key}".encode("utf-8")
        digest = hashlib.md5(seed).hexdigest()
        # Use the first 8 hex chars (32 bits) as the entropy source.
        return int(digest[:8], 16) / 0xFFFFFFFF

    @staticmethod
    def assign(visitor_id: str, experiment_key: str,
               variants: list[str],
               weights: list[float] | None = None) -> str:
        """Return the variant this visitor belongs to for ``experiment_key``.

        Pure and side-effect free — safe to call on every render. ``variants``
        must be non-empty. ``weights`` (optional) sets the relative traffic
        split; it is normalised and must match ``variants`` in length.
        """
        if not variants:
            raise ValueError("assign() requires at least one variant")

        if weights is None:
            weights = [1.0] * len(variants)
        if len(weights) != len(variants):
            raise ValueError("weights must match variants in length")

        total = float(sum(weights))
        if total <= 0:
            raise ValueError("weights must sum to a positive number")

        point = ABService._bucket(visitor_id, experiment_key) * total
        cumulative = 0.0
        for variant, weight in zip(variants, weights):
            cumulative += weight
            if point < cumulative:
                return variant
        # Floating-point safety net — return the last variant.
        return variants[-1]

    # ── Event hook ──

    @staticmethod
    def track(experiment_key: str, variant: str,
              event_type: str = EVENT_CONVERSION,
              visitor_id: str = "",
              business_id: str = "",
              metadata: dict | None = None) -> dict:
        """Record an experiment event (exposure or conversion)."""
        return ab_events_store.append({
            "business_id": business_id,
            "experiment_key": experiment_key,
            "variant": variant,
            "event_type": event_type or EVENT_CONVERSION,
            "visitor_id": visitor_id,
            "metadata": json.dumps(metadata or {}),
        })

    # ── Reporting ──

    @staticmethod
    def results(experiment_key: str | None = None,
                business_id: str | None = None) -> list[dict]:
        """Aggregate exposures and conversions per experiment/variant.

        Returns one row per ``(experiment_key, variant)`` with unique-visitor
        exposure counts, conversion counts, and a conversion rate.
        """
        rows = ab_events_store.read_all()

        # buckets[(experiment, variant)] -> {exposed_visitors, conversions}
        buckets: dict[tuple[str, str], dict] = {}
        for row in rows:
            if experiment_key and row.get("experiment_key") != experiment_key:
                continue
            if business_id and row.get("business_id") != business_id:
                continue
            key = (row.get("experiment_key", ""), row.get("variant", ""))
            bucket = buckets.setdefault(key, {
                "exposed_visitors": set(),
                "conversions": 0,
            })
            if row.get("event_type") == EVENT_EXPOSURE:
                bucket["exposed_visitors"].add(row.get("visitor_id", ""))
            elif row.get("event_type") == EVENT_CONVERSION:
                bucket["conversions"] += 1

        summary = []
        for (experiment, variant), bucket in sorted(buckets.items()):
            exposures = len(bucket["exposed_visitors"])
            conversions = bucket["conversions"]
            rate = (conversions / exposures) if exposures else 0.0
            summary.append({
                "experiment_key": experiment,
                "variant": variant,
                "exposures": exposures,
                "conversions": conversions,
                "conversion_rate": round(rate, 4),
            })
        return summary
