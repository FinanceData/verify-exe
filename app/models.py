"""pydantic 스키마. 판정 원칙 3(출처 없는 판정 금지)을 스키마 단에서 강제한다."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

ClaimType = Literal["LAW", "STAT", "PRODUCT", "TOOL_VERSION", "URL", "DATE"]
VerdictType = Literal["VALID", "CHANGED", "UNVERIFIED"]
Grade = Literal["A", "B", "C", "D"]

VERDICT_KO = {"VALID": "유효", "CHANGED": "변경됨", "UNVERIFIED": "확인불가"}
CHANGE_KIND_KO = {"replaced": "수정", "superseded": "보완"}
TYPE_KO = {
    "LAW": "법규", "STAT": "수치", "PRODUCT": "제도·상품",
    "TOOL_VERSION": "도구 버전", "URL": "링크", "DATE": "일정",
}


class Block(BaseModel):
    block_id: str
    page: int
    heading_path: str
    type: Literal["text", "table", "list"]
    text: str


class Claim(BaseModel):
    claim_id: str
    block_id: str
    heading_path: str
    page: int
    text: str
    claim_type: ClaimType
    why: str = ""
    search_query: str = ""
    knowledge_query: Optional[str] = None
    priority: int = Field(default=2, ge=1, le=3)


class Evidence(BaseModel):
    evidence_id: str
    grade: Grade
    source: Literal["web", "scholar", "knowledge", "http"]
    title: str = ""
    url: str = ""
    hostname: str = ""
    published_date: Optional[str] = None
    snippet: str = ""
    knowledge_used: bool = False
    date_in_text: bool = False  # 검색 결과에는 발행일이 없고, 공식 페이지 본문에 적힌 시점을 쓴 경우

    @property
    def when(self) -> str:
        return f"{self.published_date} (본문 표기)" if self.date_in_text else self.published_date or "발행일 없음"


def is_dated_source(e: "Evidence") -> bool:
    """판정 근거로 쓸 수 있는가: URL+발행일, 또는 출처기관이 명시된 데이터 표+dataAsOf."""
    if not e.published_date:
        return False
    return bool(e.url) or (e.knowledge_used and bool(e.hostname))


class HumanReview(BaseModel):
    status: Literal["pending", "accepted", "edited", "rejected"] = "pending"
    note: str = ""


class ClaimResult(Claim):
    verdict: VerdictType
    change_kind: Optional[Literal["replaced", "superseded"]] = None
    confidence: float = Field(ge=0, le=1)
    current_value: str = ""
    proposed_text: str = ""
    reason: str = ""
    evidence: list[Evidence] = Field(default_factory=list)
    cited_evidence_ids: list[str] = Field(default_factory=list)
    human_review: HumanReview = Field(default_factory=HumanReview)

    @model_validator(mode="after")
    def _changed_needs_source(self) -> "ClaimResult":
        # 원칙 3: CHANGED 는 출처 URL + 발행일이 있는 근거(또는 출처기관·dataAsOf 가 있는
        # Liner Premium Data 표)를 하나 이상 인용해야 한다.
        if self.verdict == "CHANGED":
            cited = [e for e in self.evidence if e.evidence_id in self.cited_evidence_ids]
            if not any(is_dated_source(e) for e in cited):
                raise ValueError(
                    f"{self.claim_id}: CHANGED 판정에 출처 URL·발행일이 있는 근거가 없음 (원칙 3)"
                )
        return self


class DocInfo(BaseModel):
    doc_id: str
    title: str
    as_of: str
    doc_date: Optional[str] = None
    pages: int


class Summary(BaseModel):
    total: int = 0
    valid: int = 0
    changed: int = 0
    unverified: int = 0
    elapsed_sec: float = 0
    cost_usd: float = 0
    api_calls: int = 0


class EvidenceReport(BaseModel):
    doc: DocInfo
    summary: Summary
    claims: list[ClaimResult]
