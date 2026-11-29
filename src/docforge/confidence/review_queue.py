"""
Human-in-the-Loop (HITL) Clinician Review Queue.

Routes extractions with Platt-calibrated confidence < threshold (default 0.85) into a
structured review queue while auto-accepting high-confidence extractions, tracking
clinician approve/override/reject adjudications and audit volume compression.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel

from docforge.models.spec import ExtractedEntity, RoutingAction


class ReviewStatus(str, Enum):
    """Lifecycle status of an item in the clinician review queue."""

    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    OVERRIDDEN = "OVERRIDDEN"
    REJECTED = "REJECTED"


class ReviewItem(BaseModel):
    """Single low-confidence extraction queued for clinician adjudication."""

    item_id: str
    document_id: str
    entity: ExtractedEntity
    status: ReviewStatus = ReviewStatus.PENDING_REVIEW
    clinician_id: Optional[str] = None
    override_code: Optional[str] = None
    override_term: Optional[str] = None
    notes: str = ""
    reviewed_at: Optional[str] = None


class ReviewQueue:
    """Manages HITL clinician review routing, adjudication, and workload compression telemetry."""

    def __init__(self, threshold: float = 0.85) -> None:
        self.threshold = threshold
        self._auto_accepted: List[tuple[str, ExtractedEntity]] = []
        self._items: Dict[str, ReviewItem] = {}
        self._counter = 0

    def ingest(self, document_id: str, entities: Sequence[ExtractedEntity]) -> List[ReviewItem]:
        """
        Partition calibrated entities into AUTO_ACCEPT (>= threshold) vs CLINICIAN_REVIEW_QUEUE (< threshold).
        Returns newly created ReviewItems for the document.
        """
        created: List[ReviewItem] = []
        for ent in entities:
            if ent.calibrated_confidence >= self.threshold:
                ent.routing_action = RoutingAction.AUTO_ACCEPT
                self._auto_accepted.append((document_id, ent))
            else:
                ent.routing_action = RoutingAction.CLINICIAN_REVIEW_QUEUE
                self._counter += 1
                item_id = f"rev-{self._counter:04d}-{ent.entity_id[-6:]}"
                item = ReviewItem(
                    item_id=item_id,
                    document_id=document_id,
                    entity=ent,
                )
                self._items[item_id] = item
                created.append(item)
        return created

    def pending_items(self, document_id: Optional[str] = None) -> List[ReviewItem]:
        """Return all pending review items, optionally filtered by document_id."""
        return [
            item
            for item in self._items.values()
            if item.status == ReviewStatus.PENDING_REVIEW
            and (document_id is None or item.document_id == document_id)
        ]

    def all_items(self, document_id: Optional[str] = None) -> List[ReviewItem]:
        """Return all queued review items regardless of adjudication status."""
        return [
            item
            for item in self._items.values()
            if document_id is None or item.document_id == document_id
        ]

    def approve(self, item_id: str, clinician_id: str = "clinician-1", notes: str = "") -> ReviewItem:
        """Approve a queued extraction as clinically accurate."""
        if item_id not in self._items:
            raise KeyError(f"Unknown review item_id '{item_id}'")
        item = self._items[item_id]
        item.status = ReviewStatus.APPROVED
        item.clinician_id = clinician_id
        item.notes = notes
        item.reviewed_at = datetime.now(timezone.utc).isoformat()
        return item

    def override(
        self,
        item_id: str,
        new_code: str,
        new_term: str,
        clinician_id: str = "clinician-1",
        notes: str = "",
    ) -> ReviewItem:
        """Override a queued extraction with clinician-supplied code and canonical term."""
        if item_id not in self._items:
            raise KeyError(f"Unknown review item_id '{item_id}'")
        item = self._items[item_id]
        item.status = ReviewStatus.OVERRIDDEN
        item.override_code = new_code
        item.override_term = new_term
        item.clinician_id = clinician_id
        item.notes = notes
        item.reviewed_at = datetime.now(timezone.utc).isoformat()
        item.entity.code = new_code
        item.entity.normalized_term = new_term
        item.entity.calibrated_confidence = 1.0
        return item

    def reject(self, item_id: str, clinician_id: str = "clinician-1", notes: str = "") -> ReviewItem:
        """Reject a false-positive queued extraction so it is excluded from downstream exports."""
        if item_id not in self._items:
            raise KeyError(f"Unknown review item_id '{item_id}'")
        item = self._items[item_id]
        item.status = ReviewStatus.REJECTED
        item.clinician_id = clinician_id
        item.notes = notes
        item.reviewed_at = datetime.now(timezone.utc).isoformat()
        return item

    def resolved_entities(self, document_id: Optional[str] = None) -> List[ExtractedEntity]:
        """
        Return finalized entities ready for EHR serialization: all AUTO_ACCEPT entities plus
        APPROVED and OVERRIDDEN review items (excluding REJECTED items).
        """
        out: List[ExtractedEntity] = [
            ent
            for doc_id, ent in self._auto_accepted
            if document_id is None or doc_id == document_id
        ]
        for item in self._items.values():
            if document_id is not None and item.document_id != document_id:
                continue
            if item.status in (ReviewStatus.APPROVED, ReviewStatus.OVERRIDDEN):
                out.append(item.entity)
        out.sort(key=lambda e: (e.start_char, -e.end_char))
        return out

    def audit_metrics(self) -> Dict[str, Any]:
        """Compute clinician audit compression telemetry relative to 100% manual chart review."""
        auto_count = len(self._auto_accepted)
        queued_count = len(self._items)
        total = auto_count + queued_count
        pending_count = sum(1 for i in self._items.values() if i.status == ReviewStatus.PENDING_REVIEW)
        reviewed_count = queued_count - pending_count
        reduction_pct = round((auto_count / total) * 100.0, 1) if total > 0 else 0.0
        return {
            "threshold": self.threshold,
            "total_entities": total,
            "auto_accepted_count": auto_count,
            "review_queue_count": queued_count,
            "pending_count": pending_count,
            "reviewed_count": reviewed_count,
            "audit_volume_reduction_pct": reduction_pct,
        }
