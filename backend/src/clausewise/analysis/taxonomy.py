import re

from clausewise.analysis.text import fold

CLAUSE_TYPES: dict[str, tuple[str, ...]] = {
    "parties": ("partes", "contratante", "contratada", "qualificacao", "parties", "between", "hereinafter"),
    "scope": ("objeto", "escopo", "servicos", "scope", "services", "purpose", "deliverables"),
    "payment": (
        "pagamento",
        "preco",
        "remuneracao",
        "honorarios",
        "fatura",
        "nota fiscal",
        "payment",
        "fees",
        "invoice",
        "price",
    ),
    "term": ("vigencia", "prazo de vigencia", "renovacao", "term", "duration", "renewal", "effective date"),
    "termination": (
        "rescisao",
        "resilicao",
        "extincao",
        "denuncia",
        "termination",
        "terminate",
        "cancellation",
        "rescindir",
    ),
    "liability": (
        "responsabilidade",
        "limitacao de responsabilidade",
        "danos",
        "liability",
        "damages",
        "limitation of liability",
    ),
    "indemnification": (
        "indenizacao",
        "indenizar",
        "ressarcir",
        "indemnify",
        "indemnification",
        "indemnity",
        "hold harmless",
    ),
    "confidentiality": (
        "confidencialidade",
        "sigilo",
        "confidencial",
        "confidential",
        "confidentiality",
        "non-disclosure",
        "nda",
    ),
    "data_protection": (
        "lgpd",
        "dados pessoais",
        "protecao de dados",
        "13.709",
        "gdpr",
        "personal data",
        "data protection",
    ),
    "intellectual_property": (
        "propriedade intelectual",
        "direitos autorais",
        "intellectual property",
        "copyright",
        "license",
        "licenca",
    ),
    "non_compete": (
        "nao concorrencia",
        "nao-concorrencia",
        "exclusividade",
        "non-compete",
        "non compete",
        "exclusivity",
        "non-solicit",
    ),
    "governing_law": ("foro", "legislacao aplicavel", "lei aplicavel", "governing law", "jurisdiction", "venue"),
    "dispute_resolution": ("arbitragem", "mediacao", "arbitration", "mediation", "dispute"),
    "force_majeure": ("forca maior", "caso fortuito", "force majeure", "act of god"),
    "penalties": (
        "multa",
        "penalidade",
        "clausula penal",
        "juros de mora",
        "penalty",
        "late fee",
        "liquidated damages",
    ),
    "warranties": ("garantia", "garantias", "declaracoes", "warranty", "warranties", "representations"),
}

TYPE_LABELS = {
    "parties": "Parties",
    "scope": "Scope",
    "payment": "Payment",
    "term": "Term and renewal",
    "termination": "Termination",
    "liability": "Liability",
    "indemnification": "Indemnification",
    "confidentiality": "Confidentiality",
    "data_protection": "Data protection",
    "intellectual_property": "Intellectual property",
    "non_compete": "Non-compete",
    "governing_law": "Governing law",
    "dispute_resolution": "Dispute resolution",
    "force_majeure": "Force majeure",
    "penalties": "Penalties",
    "warranties": "Warranties",
    "other": "Other",
}


_PATTERNS = {
    clause_type: [re.compile(rf"\b{re.escape(keyword)}\b") for keyword in keywords]
    for clause_type, keywords in CLAUSE_TYPES.items()
}


def classify(heading: str, text: str) -> str:
    folded_heading = fold(heading)
    folded_text = fold(text[:4000])
    scores = {
        clause_type: sum(
            3 * len(pattern.findall(folded_heading)) + len(pattern.findall(folded_text)) for pattern in patterns
        )
        for clause_type, patterns in _PATTERNS.items()
    }
    best = max(scores, key=lambda clause_type: scores[clause_type])
    return best if scores[best] > 0 else "other"
