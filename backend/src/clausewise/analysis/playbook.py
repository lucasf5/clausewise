import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from clausewise.analysis.text import fold
from clausewise.models import Severity


@dataclass(frozen=True, slots=True)
class ClauseView:
    index: int
    heading: str
    text: str
    clause_type: str


@dataclass(frozen=True, slots=True)
class FindingDraft:
    rule: str
    severity: Severity
    title: str
    explanation: str
    recommendation: str
    clause_index: int | None = None
    evidence: str | None = None


_DAYS = re.compile(r"(\d{1,3})\s*(?:\([^)]{1,30}\)\s*)?(?:dias|days)")
_MONTHS = re.compile(r"(\d{1,3})\s*(?:\([^)]{1,30}\)\s*)?(?:meses|months)")
_YEARS = re.compile(r"(\d{1,2})\s*(?:\([^)]{1,30}\)\s*)?(?:anos|years)")
_PERCENT = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*%")


def _evidence(text: str, pattern: re.Pattern[str] | str) -> str | None:
    folded = fold(text)
    match = re.search(pattern, folded)
    if match is None:
        return None
    start = text.rfind(" ", 0, max(0, match.start() - 40)) + 1
    end_space = text.find(" ", min(len(text), match.end() + 120))
    end = len(text) if end_space == -1 else end_space
    return ("…" if start else "") + " ".join(text[start:end].split()) + ("…" if end < len(text) else "")


def _months(folded: str) -> int | None:
    values = [int(value) for value in _MONTHS.findall(folded)] + [int(value) * 12 for value in _YEARS.findall(folded)]
    return max(values) if values else None


def _unlimited_liability(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    pattern = r"ilimitad|integral(mente)? responsav|unlimited|without limit|sem qualquer limit"
    if clause.clause_type == "liability" and re.search(pattern, folded):
        return FindingDraft(
            rule="unlimited_liability",
            severity=Severity.HIGH,
            title="Liability is uncapped",
            explanation="One party can be held liable without any monetary limit.",
            recommendation="Cap liability at the fees paid in the last 12 months and exclude indirect damages.",
            clause_index=clause.index,
            evidence=_evidence(clause.text, pattern),
        )
    return None


def _auto_renewal(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    pattern = r"renova(r|da|do|cao)?[^.]{0,40}automatica|automaticamente renova|automatically renew|auto-renew"
    if not re.search(pattern, folded):
        return None
    notice = [int(days) for days in _DAYS.findall(folded)]
    long_notice = bool(notice) and max(notice) > 60
    return FindingDraft(
        rule="auto_renewal",
        severity=Severity.HIGH if long_notice else Severity.MEDIUM,
        title="Renews automatically",
        explanation=(
            f"The contract renews on its own and requires {max(notice)} days' notice to stop it."
            if long_notice
            else "The contract renews on its own unless someone acts in time."
        ),
        recommendation="Track the renewal date and negotiate a notice period of 30 days or less.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, pattern),
    )


def _termination_without_cause(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    pattern = r"a qualquer (tempo|momento)[^.]{0,60}(sem|independente)[^.]{0,30}(justa causa|motivo)|at any time[^.]{0,60}without cause|for convenience"
    if clause.clause_type != "termination" or not re.search(pattern, folded):
        return None
    notice = [int(days) for days in _DAYS.findall(folded)]
    if notice and min(notice) >= 30:
        return None
    return FindingDraft(
        rule="short_termination_notice",
        severity=Severity.MEDIUM,
        title="Can be terminated at short notice",
        explanation=(
            f"Termination without cause needs only {min(notice)} days' notice."
            if notice
            else "Termination without cause is allowed with no minimum notice period."
        ),
        recommendation="Require at least 30 days' notice and payment for work already delivered.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, pattern),
    )


def _long_payment_terms(clause: ClauseView) -> FindingDraft | None:
    if clause.clause_type != "payment":
        return None
    days = [int(value) for value in _DAYS.findall(fold(clause.text))]
    if not days or max(days) <= 60:
        return None
    return FindingDraft(
        rule="long_payment_terms",
        severity=Severity.MEDIUM,
        title=f"Payment due in {max(days)} days",
        explanation="Payment terms above 60 days put pressure on cash flow.",
        recommendation="Negotiate 30 days or less, with interest on late payments.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, rf"{max(days)}\s*(\([^)]*\)\s*)?(dias|days)"),
    )


def _non_compete(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    pattern = r"nao[- ]concorr|nao podera[^.]{0,60}(concorr|prestar servicos? (a|para) concorrent)|non-compete|shall not compete"
    if not re.search(pattern, folded):
        return None
    months = _months(folded)
    long_restriction = months is not None and months > 24
    return FindingDraft(
        rule="non_compete",
        severity=Severity.HIGH if long_restriction else Severity.MEDIUM,
        title="Restricts working with competitors",
        explanation=(
            f"The restriction lasts {months} months, which courts often consider excessive."
            if long_restriction
            else "A non-compete limits future business and must be limited in time, territory and scope."
        ),
        recommendation="Limit it to 12 months, a defined territory and direct competitors, with compensation.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, pattern),
    )


def _high_penalty(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    if not re.search(r"multa|penalidade|penalty|liquidated damages", folded):
        return None
    rates = [float(value.replace(",", ".")) for value in _PERCENT.findall(folded)]
    if not rates or max(rates) < 20:
        return None
    return FindingDraft(
        rule="high_penalty",
        severity=Severity.MEDIUM,
        title=f"Penalty of {max(rates):g}%",
        explanation="Contractual penalties of 20% or more of the contract value are often reduced in court but still create leverage.",
        recommendation="Keep penalties proportional, usually 10% or less, and make them mutual.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, _PERCENT),
    )


def _broad_ip_assignment(clause: ClauseView) -> FindingDraft | None:
    folded = fold(clause.text)
    pattern = r"(cede|transfere)[^.]{0,80}(todos|totalidade)[^.]{0,40}direitos|assigns? all (right|intellectual)|all intellectual property[^.]{0,40}(belong|vest)"
    if clause.clause_type != "intellectual_property" or not re.search(pattern, folded):
        return None
    if re.search(r"pre-?existente|background|preexisting|pre-existing", folded):
        return None
    return FindingDraft(
        rule="broad_ip_assignment",
        severity=Severity.MEDIUM,
        title="Transfers all intellectual property",
        explanation="Everything produced, possibly including pre-existing tools and know-how, moves to the other party.",
        recommendation="Carve out pre-existing IP and grant a license instead of a full assignment where possible.",
        clause_index=clause.index,
        evidence=_evidence(clause.text, pattern),
    )


CLAUSE_RULES: tuple[Callable[[ClauseView], FindingDraft | None], ...] = (
    _unlimited_liability,
    _auto_renewal,
    _termination_without_cause,
    _long_payment_terms,
    _non_compete,
    _high_penalty,
    _broad_ip_assignment,
)


def _missing(types: set[str], clauses: Sequence[ClauseView]) -> list[FindingDraft]:
    drafts: list[FindingDraft] = []
    full_text = fold(" ".join(clause.text for clause in clauses))

    if "liability" not in types:
        drafts.append(
            FindingDraft(
                rule="missing_liability_cap",
                severity=Severity.HIGH,
                title="No limitation of liability",
                explanation="Without a liability clause, damages are governed by default law and have no contractual cap.",
                recommendation="Add a mutual cap tied to the contract value and exclude lost profits.",
            )
        )
    if "termination" not in types:
        drafts.append(
            FindingDraft(
                rule="missing_termination",
                severity=Severity.MEDIUM,
                title="No termination clause",
                explanation="The contract does not say how either party can end it or what happens afterwards.",
                recommendation="Define termination for cause, for convenience with notice, and post-termination duties.",
            )
        )
    if "confidentiality" not in types:
        drafts.append(
            FindingDraft(
                rule="missing_confidentiality",
                severity=Severity.LOW,
                title="No confidentiality clause",
                explanation="Information shared under the contract is not contractually protected.",
                recommendation="Add mutual confidentiality obligations that survive termination.",
            )
        )
    handles_personal_data = re.search(r"dados pessoais|personal data|titular|data subject|cpf", full_text)
    if handles_personal_data and "data_protection" not in types:
        drafts.append(
            FindingDraft(
                rule="missing_data_protection",
                severity=Severity.HIGH,
                title="Personal data without data protection terms",
                explanation="Personal data is mentioned, but roles, security duties and breach notification are not defined.",
                recommendation="Add LGPD/GDPR terms: controller and processor roles, security measures and incident notice.",
            )
        )
    return drafts


def review(clauses: Sequence[ClauseView]) -> list[FindingDraft]:
    drafts = [draft for clause in clauses for rule in CLAUSE_RULES if (draft := rule(clause)) is not None]
    return drafts + _missing({clause.clause_type for clause in clauses}, clauses)


SEVERITY_WEIGHTS = {Severity.HIGH: 25, Severity.MEDIUM: 10, Severity.LOW: 4}


def risk_score(drafts: Sequence[FindingDraft]) -> int:
    return min(100, sum(SEVERITY_WEIGHTS[draft.severity] for draft in drafts))
