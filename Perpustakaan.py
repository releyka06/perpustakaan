from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
import json
import os


@dataclass
class Book:
    id: str
    judul: str
    penulis: str
    harga: int
    konten: str  # "fiksi" | "nonfiksi"
    tag: List[str] = field(default_factory=list)


@dataclass
class Recommendation:
    book: Book
    score: int = 0
    reasons: List[str] = field(default_factory=list)


@dataclass
class Rule:
    name: str
    # when(book, facts) -> bool
    when: Callable[[Book, Dict[str, Any]], bool]
    # then(book, facts, wm) -> changed?
    then: Callable[[Book, Dict[str, Any], "WorkingMemory"], bool]


@dataclass
class WorkingMemory:
    # key: book_id
    recs: Dict[str, Recommendation] = field(default_factory=dict)
    # fired flags to prevent infinite re-firing
    fired: Set[Tuple[str, str]] = field(default_factory=set)

    def add_reason(self, book: Book, reason: str, score_inc: int) -> bool:
        """
        Add recommendation or append a new reason. Return True if memory changed.
        """
        if book.id not in self.recs:
            self.recs[book.id] = Recommendation(book=book, score=0, reasons=[])

        rec = self.recs[book.id]
        changed = False

        if reason not in rec.reasons:
            rec.reasons.append(reason)
            changed = True

        # score can still increase even if reason already exists, but we keep it stable:
        # only increase when reason is newly added to keep forward-chaining monotonic.
        if changed:
            rec.score += score_inc

        return changed

    def as_sorted_list(self) -> List[Recommendation]:
        # Sort by score desc, then harga asc, then judul asc
        return sorted(
            self.recs.values(),
            key=lambda r: (-r.score, r.book.harga, r.book.judul.lower()),
        )


def load_books(json_path: str) -> List[Book]:
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"File data tidak ditemukan: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    books: List[Book] = []
    for b in data.get("books", []):
        books.append(
            Book(
                id=str(b["id"]),
                judul=str(b["judul"]),
                penulis=str(b["penulis"]),
                harga=int(b["harga"]),
                konten=str(b["konten"]).lower().strip(),
                tag=list(b.get("tag", [])),
            )
        )
    return books


def normalize_text(s: Optional[str]) -> str:
    return (s or "").strip().lower()


def build_rules() -> List[Rule]:
    """
    Aturan dibuat monotonic: menambah facts/reason, tidak menghapus.
    Ini cocok untuk forward chaining.
    """

    def when_author_match(book: Book, facts: Dict[str, Any]) -> bool:
        author = normalize_text(facts.get("author"))
        if not author:
            return False
        # match substring supaya fleksibel (misal "tere" cocok "Tere Liye")
        return author in normalize_text(book.penulis)

    def then_author_match(book: Book, facts: Dict[str, Any], wm: WorkingMemory) -> bool:
        reason = f"Penulis cocok: '{facts.get('author')}' cocok dengan '{book.penulis}'."
        return wm.add_reason(book, reason, score_inc=5)

    def when_content_match(book: Book, facts: Dict[str, Any]) -> bool:
        content = normalize_text(facts.get("content"))
        if content not in ("fiksi", "nonfiksi"):
            return False
        return normalize_text(book.konten) == content

    def then_content_match(book: Book, facts: Dict[str, Any], wm: WorkingMemory) -> bool:
        reason = f"Konten cocok: kamu memilih '{facts.get('content')}', buku ini '{book.konten}'."
        return wm.add_reason(book, reason, score_inc=3)

    def when_price_within(book: Book, facts: Dict[str, Any]) -> bool:
        max_price = facts.get("max_price")
        if max_price is None:
            return False
        try:
            mp = int(max_price)
        except (TypeError, ValueError):
            return False
        return book.harga <= mp

    def then_price_within(book: Book, facts: Dict[str, Any], wm: WorkingMemory) -> bool:
        mp = int(facts["max_price"])
        reason = f"Sesuai budget: harga {book.harga:,} ≤ budget {mp:,}."
        return wm.add_reason(book, reason, score_inc=3)

    def when_budget_and_content(book: Book, facts: Dict[str, Any]) -> bool:
        # kombinasi: content match + price within
        return when_content_match(book, facts) and when_price_within(book, facts)

    def then_budget_and_content(book: Book, facts: Dict[str, Any], wm: WorkingMemory) -> bool:
        mp = int(facts["max_price"])
        reason = (
            f"Kombinasi kuat: genre '{book.konten}' cocok dan harganya {book.harga:,} masih ≤ {mp:,}."
        )
        return wm.add_reason(book, reason, score_inc=4)

    def when_very_affordable(book: Book, facts: Dict[str, Any]) -> bool:
        # “sangat terjangkau” jika <= 70% dari budget
        max_price = facts.get("max_price")
        if max_price is None:
            return False
        try:
            mp = int(max_price)
        except (TypeError, ValueError):
            return False
        return book.harga <= int(0.7 * mp)

    def then_very_affordable(book: Book, facts: Dict[str, Any], wm: WorkingMemory) -> bool:
        mp = int(facts["max_price"])
        reason = f"Nilai bagus: harga {book.harga:,} jauh di bawah budget {mp:,} (≤ 70%)."
        return wm.add_reason(book, reason, score_inc=2)

    rules = [
        Rule("R_AUTHOR_MATCH", when_author_match, then_author_match),
        Rule("R_CONTENT_MATCH", when_content_match, then_content_match),
        Rule("R_PRICE_WITHIN", when_price_within, then_price_within),
        Rule("R_BUDGET_AND_CONTENT", when_budget_and_content, then_budget_and_content),
        Rule("R_VERY_AFFORDABLE", when_very_affordable, then_very_affordable),
    ]
    return rules


def forward_chaining_recommend(
    books: List[Book],
    facts: Dict[str, Any],
    max_cycles: int = 10,
) -> WorkingMemory:
    """
    Forward Chaining:
    - Mulai dari fakta input user (facts).
    - Coba tembak aturan ke setiap buku.
    - Jika ada perubahan pada working memory, ulangi sampai fixpoint.
    """
    wm = WorkingMemory()
    rules = build_rules()

    for _cycle in range(max_cycles):
        changed_any = False

        for book in books:
            for rule in rules:
                fired_key = (rule.name, book.id)
                if fired_key in wm.fired:
                    continue

                if rule.when(book, facts):
                    changed = rule.then(book, facts, wm)
                    # Tandai sudah dicoba/ditembak untuk book ini agar tidak berulang tanpa henti
                    wm.fired.add(fired_key)
                    if changed:
                        changed_any = True

        if not changed_any:
            break

    return wm


def explain_input_summary(facts: Dict[str, Any]) -> List[str]:
    summary: List[str] = []
    author = (facts.get("author") or "").strip()
    content = (facts.get("content") or "").strip()
    max_price = facts.get("max_price")

    if author:
        summary.append(f"- Penulis: {author}")
    if content:
        summary.append(f"- Konten: {content}")
    if max_price is not None and str(max_price).strip() != "":
        summary.append(f"- Budget maks: {int(max_price):,}")
    if not summary:
        summary.append("- (Tidak ada preferensi yang diisi; sistem hanya bisa memberi hasil jika ada kriteria.)")
    return summary
