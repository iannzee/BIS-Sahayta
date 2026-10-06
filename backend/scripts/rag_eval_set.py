"""
BIS RAG Evaluation Dataset — 25 representative questions.

Covers: general BIS, specific standard lookup, certification process, QCO,
        procedures, IS number variants, and questions whose answers are NOT
        in the current knowledge base.

Format per entry:
  question         : The user's natural language question
  expected_in_db   : True if the answer SHOULD exist in the RAG index
  relevant_keywords: Keywords/IS numbers that should appear in retrieved chunks
  expected_source  : Metadata field values (is_number or source_type) expected in Top-5
  notes            : Explanation of expected result or known gap
"""

EVALUATION_SET = [
    # ── General BIS ──────────────────────────────────────────────────────────
    {
        "id": "gen-001",
        "question": "What is BIS?",
        "expected_in_db": True,
        "relevant_keywords": ["Bureau of Indian Standards", "national standards body", "India", "BIS Act"],
        "expected_source": "BIS_OVERVIEW",
        "notes": "Foundational question — should always hit the general overview chunk.",
    },
    {
        "id": "gen-002",
        "question": "What are the main functions of BIS?",
        "expected_in_db": True,
        "relevant_keywords": ["formulate", "ISI mark", "hallmarking", "testing", "calibration"],
        "expected_source": "BIS_OVERVIEW",
        "notes": "Functions chunk.",
    },
    {
        "id": "gen-003",
        "question": "Under which Act does BIS operate?",
        "expected_in_db": True,
        "relevant_keywords": ["BIS Act 2016", "Bureau of Indian Standards Act"],
        "expected_source": "BIS_ACT",
        "notes": "BIS Act 2016 chunk.",
    },
    {
        "id": "gen-004",
        "question": "How do I contact BIS?",
        "expected_in_db": True,
        "relevant_keywords": ["Manak Bhavan", "New Delhi", "regional offices", "bis.gov.in"],
        "expected_source": "BIS_CONTACT",
        "notes": "Contact info chunk.",
    },
    # ── ISI Mark / Certification ──────────────────────────────────────────────
    {
        "id": "cert-001",
        "question": "How do I apply for a BIS ISI mark licence?",
        "expected_in_db": True,
        "relevant_keywords": ["Manak Online", "application", "BIS-recognised labs", "test reports"],
        "expected_source": "BIS_CERTIFICATION",
        "notes": "Application process chunk.",
    },
    {
        "id": "cert-002",
        "question": "What is the validity of a BIS product certification licence?",
        "expected_in_db": True,
        "relevant_keywords": ["one year", "renewal", "annual", "licence"],
        "expected_source": "BIS_CERTIFICATION",
        "notes": "Licence validity chunk.",
    },
    {
        "id": "cert-003",
        "question": "What happens during BIS surveillance of a licensee?",
        "expected_in_db": True,
        "relevant_keywords": ["surveillance", "factory inspection", "market surveillance", "non-conformance"],
        "expected_source": "BIS_CERTIFICATION",
        "notes": "Surveillance chunk.",
    },
    {
        "id": "cert-004",
        "question": "What is the Manak Online portal used for?",
        "expected_in_db": True,
        "relevant_keywords": ["manakonline.in", "portal", "licence", "renewal", "registration"],
        "expected_source": "BIS_PORTAL",
        "notes": "Manak Online chunk.",
    },
    {
        "id": "cert-005",
        "question": "Can foreign manufacturers get BIS certification?",
        "expected_in_db": True,
        "relevant_keywords": ["FMCS", "Foreign Manufacturer", "import", "overseas"],
        "expected_source": "BIS_CERTIFICATION",
        "notes": "FMCS chunk.",
    },
    {
        "id": "cert-006",
        "question": "How are BIS certification fees calculated?",
        "expected_in_db": True,
        "relevant_keywords": ["fees", "annual licence fee", "marking fee", "application fee"],
        "expected_source": "BIS_CERTIFICATION",
        "notes": "Fees chunk.",
    },
    # ── Compulsory Certification / QCO ───────────────────────────────────────
    {
        "id": "qco-001",
        "question": "What is a Quality Control Order (QCO)?",
        "expected_in_db": True,
        "relevant_keywords": ["Quality Control Order", "mandatory", "Section 16", "BIS Act"],
        "expected_source": "BIS_QCO",
        "notes": "QCO overview chunk.",
    },
    {
        "id": "qco-002",
        "question": "Is certification compulsory for electrical water heaters in India?",
        "expected_in_db": True,
        "relevant_keywords": ["QCO", "2023", "electrical", "water heater", "compulsory", "IS 302", "IS 2082"],
        "expected_source": "BIS_COMPULSORY",
        "notes": "Compulsory certification + water heater QCO.",
    },
    {
        "id": "qco-003",
        "question": "Which products require mandatory BIS certification?",
        "expected_in_db": True,
        "relevant_keywords": ["cement", "steel", "electrical appliances", "toys", "helmets", "mandatory"],
        "expected_source": "BIS_COMPULSORY",
        "notes": "Compulsory certification list chunk.",
    },
    # ── IS Standard Lookup — Various Formats ─────────────────────────────────
    {
        "id": "std-001",
        "question": "What is IS 302?",
        "expected_in_db": True,
        "relevant_keywords": ["household electrical appliances", "safety", "water heater", "IS 302"],
        "expected_source": "IS 302",
        "notes": "Direct IS 302 lookup — must hit IS 302 general knowledge + indexed chunks.",
    },
    {
        "id": "std-002",
        "question": "Tell me about IS302 standard.",
        "expected_in_db": True,
        "relevant_keywords": ["IS 302", "household", "electrical appliances"],
        "expected_source": "IS 302",
        "notes": "IS302 without space — tests query normalization.",
    },
    {
        "id": "std-003",
        "question": "What does IS 302 Part 2 Section 21 cover?",
        "expected_in_db": True,
        "relevant_keywords": ["stationary storage", "electric water heater", "IS 302 Part 2"],
        "expected_source": "IS 302 Part 2 Sec 21",
        "notes": "Specific section lookup — must hit both the knowledge chunk and the PM_302-2-21 indexed chunks.",
    },
    {
        "id": "std-004",
        "question": "What is the scope of IS 2082?",
        "expected_in_db": True,
        "relevant_keywords": ["IS 2082", "domestic water heating", "electrical"],
        "expected_source": "IS 2082",
        "notes": "IS 2082 standard.",
    },
    {
        "id": "std-005",
        "question": "What is IS 17150?",
        "expected_in_db": True,
        "relevant_keywords": ["IS 17150", "mini domestic water heater", "PNG", "piped natural gas"],
        "expected_source": "IS 17150",
        "notes": "IS 17150 chunk + amendment chunks.",
    },
    {
        "id": "std-006",
        "question": "What is IS-368?",
        "expected_in_db": True,
        "relevant_keywords": ["IS 368", "electric water heater", "storage"],
        "expected_source": "IS 368",
        "notes": "IS-368 with hyphen — tests query normalization.",
    },
    # ── Consumer ─────────────────────────────────────────────────────────────
    {
        "id": "con-001",
        "question": "How can I verify if a product has genuine BIS certification?",
        "expected_in_db": True,
        "relevant_keywords": ["BIS Care app", "licence verification", "manakonline", "bis.gov.in"],
        "expected_source": "BIS_CONSUMER",
        "notes": "Consumer verification chunk.",
    },
    {
        "id": "con-002",
        "question": "How do I file a complaint about a fake ISI mark?",
        "expected_in_db": True,
        "relevant_keywords": ["complaint", "grievances@bis.gov.in", "BIS Care app", "regional office"],
        "expected_source": "BIS_CONSUMER",
        "notes": "Consumer complaint chunk.",
    },
    # ── Questions NOT in the Database (expected_in_db=False) ─────────────────
    {
        "id": "gap-001",
        "question": "What are the requirements of IS 1367 for fasteners?",
        "expected_in_db": False,
        "relevant_keywords": ["IS 1367", "fasteners", "bolts", "nuts"],
        "expected_source": None,
        "notes": "IS 1367 is NOT in the knowledge base. AI should acknowledge the gap.",
    },
    {
        "id": "gap-002",
        "question": "What is the BIS standard for drinking water pipes?",
        "expected_in_db": False,
        "relevant_keywords": ["IS 4984", "IS 12235", "drinking water", "pipes", "PVC"],
        "expected_source": None,
        "notes": "Drinking water pipe standards are NOT indexed. AI should say so.",
    },
    {
        "id": "gap-003",
        "question": "What is the BIS certification process for toys?",
        "expected_in_db": False,
        "relevant_keywords": ["toys", "IS 9873", "QCO", "toy safety"],
        "expected_source": None,
        "notes": "Toy certification details are NOT indexed. Only general compulsory certification mention.",
    },
    {
        "id": "gap-004",
        "question": "What is the IS standard for cement used in construction?",
        "expected_in_db": False,
        "relevant_keywords": ["IS 269", "IS 455", "cement", "OPC", "PPC"],
        "expected_source": None,
        "notes": "Cement standards are NOT in the knowledge base.",
    },
]


if __name__ == "__main__":
    import json, sys, os

    # Quick sanity print
    in_db = sum(1 for q in EVALUATION_SET if q["expected_in_db"])
    not_in_db = sum(1 for q in EVALUATION_SET if not q["expected_in_db"])
    print(f"Evaluation set: {len(EVALUATION_SET)} questions")
    print(f"  Expected in DB: {in_db}")
    print(f"  Expected NOT in DB (gap test): {not_in_db}")
    print()
    for q in EVALUATION_SET:
        print(f"[{q['id']}] {q['question'][:80]}")
