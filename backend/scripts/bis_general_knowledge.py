"""
BIS General Knowledge — Authoritative chunks for RAG ingestion.

Source: Bureau of Indian Standards (https://www.bis.gov.in), BIS Act 2016,
        official BIS certification scheme documentation.
Authority: BIS (Government of India Ministry of Consumer Affairs)
Usage: Run this script to APPEND BIS general knowledge to the existing
       FAISS vector store without removing existing product-standard chunks.

Usage:
    cd backend
    python scripts/bis_general_knowledge.py

Requirements: faiss-cpu, sentence-transformers, numpy, pickle (stdlib)
"""
from __future__ import annotations

import os
import pickle
import sys
import uuid
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Ensure HF_HUB_OFFLINE so we don't hit the network
# ---------------------------------------------------------------------------
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

# ---------------------------------------------------------------------------
# Path setup — resolve backend root
# ---------------------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent.parent
VS_DIR = BACKEND_DIR / "storage" / "vectorstore"
EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
INDEX_FILE = VS_DIR / "bis_documents.index"
META_FILE = VS_DIR / "bis_documents_metadata.pkl"
DOCS_FILE = VS_DIR / "bis_documents_documents.pkl"
IDS_FILE = VS_DIR / "bis_documents_ids.pkl"

# ---------------------------------------------------------------------------
# Authoritative BIS General Knowledge Chunks
# All text is based on public BIS official documentation and the BIS Act 2016.
# Source URL: https://www.bis.gov.in
# ---------------------------------------------------------------------------

BIS_KNOWLEDGE_CHUNKS: list[dict] = [
    # ── BIS Overview ──────────────────────────────────────────────────────────
    {
        "text": (
            "BIS (Bureau of Indian Standards) is the National Standards Body of India, "
            "established under the Bureau of Indian Standards Act, 2016 (BIS Act 2016). "
            "It operates under the Ministry of Consumer Affairs, Food and Public Distribution, "
            "Government of India. BIS was originally established under the Bureau of Indian "
            "Standards Act, 1986. BIS formulates Indian Standards, runs product certification "
            "schemes, operates hallmarking for gold and silver jewellery, and provides "
            "testing and calibration laboratory services across India."
        ),
        "metadata": {
            "source_type": "BIS_OVERVIEW",
            "authority": "BIS",
            "title": "About BIS",
            "section": "Overview",
            "url": "https://www.bis.gov.in/about-us/overview/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "BIS Mandate and Functions: BIS is mandated to (1) formulate Indian Standards, "
            "(2) promote quality standards and mark goods with the Standard Mark (ISI Mark), "
            "(3) operate the Compulsory Registration Scheme (CRS), "
            "(4) conduct hallmarking of gold and silver jewellery, "
            "(5) maintain and operate testing and calibration laboratories, "
            "(6) operate Management System Certification (MSC) schemes, "
            "(7) conduct training and education programmes, "
            "(8) promote consumer interest and build national quality infrastructure."
        ),
        "metadata": {
            "source_type": "BIS_OVERVIEW",
            "authority": "BIS",
            "title": "BIS Functions and Mandate",
            "section": "Functions",
            "url": "https://www.bis.gov.in/about-us/overview/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "BIS Act 2016: The Bureau of Indian Standards Act, 2016 is the principal legislation "
            "governing BIS. It replaced the earlier BIS Act of 1986. Key features of the BIS Act 2016: "
            "it enables the Central Government to notify any article/process/service for compulsory "
            "certification (Section 16), establishes BIS as a body corporate with a Governing Council, "
            "introduces the concept of hallmarking as a statutory requirement for gold jewellery, "
            "provides for conformity assessment of products and systems, and empowers BIS to grant "
            "licences for use of the Standard Mark."
        ),
        "metadata": {
            "source_type": "BIS_ACT",
            "authority": "BIS/Government of India",
            "title": "Bureau of Indian Standards Act, 2016",
            "section": "Overview",
            "url": "https://www.bis.gov.in/about-us/bis-act-rules-regulations/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Product Certification (ISI Mark) ─────────────────────────────────────
    {
        "text": (
            "BIS Product Certification Scheme (ISI Mark): The ISI mark is India's foremost "
            "quality certification mark for industrial products. Manufacturers who want to use the "
            "ISI mark on their products must obtain a BIS licence. The licence grants the right to "
            "use the Standard Mark (ISI Mark) on products that conform to a specified Indian Standard. "
            "The scheme operates under the BIS Act 2016 and BIS (Conformity Assessment) Regulations, 2018. "
            "Products can be either voluntarily or compulsorily certified under the scheme."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "Product Certification (ISI Mark Scheme)",
            "section": "Overview",
            "url": "https://www.bis.gov.in/product-certification/isi-mark-scheme/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "BIS Product Certification — Application Process: To apply for a BIS ISI mark licence, "
            "manufacturers must: (1) Identify the relevant Indian Standard (IS) for their product. "
            "(2) Register on the BIS portal (Manak Online: www.manakonline.in). "
            "(3) Submit the application with required documents: factory details, test reports from "
            "BIS-recognised labs, quality control plan, list of raw materials/components, "
            "and the prescribed application fee. "
            "(4) BIS grants an initial licence valid for one year; renewal is annual. "
            "(5) BIS conducts factory inspections and surveillance audits after grant."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "ISI Mark Licence Application Process",
            "section": "Application",
            "url": "https://www.bis.gov.in/product-certification/isi-mark-scheme/how-to-apply/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "BIS Licence Grant and Validity: A BIS product certification licence is initially valid "
            "for one year from the date of grant. It must be renewed annually by filing a renewal "
            "application on the BIS Manak Online portal before the expiry date. "
            "BIS may suspend or cancel a licence if the licensee fails to maintain product conformance, "
            "does not cooperate with surveillance audits, or violates any condition of the licence. "
            "The licence number is printed on the product along with the ISI mark."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "BIS Licence Validity and Renewal",
            "section": "Validity",
            "url": "https://www.bis.gov.in/product-certification/isi-mark-scheme/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "BIS Surveillance: After granting a licence, BIS conducts regular surveillance to ensure "
            "continued product conformance. Surveillance activities include: "
            "(1) Planned factory inspections (announced and unannounced). "
            "(2) Market surveillance — BIS officers purchase marked products from the market and test them. "
            "(3) Review of internal quality control records maintained by the licensee. "
            "If non-conformances are found, BIS issues a notice; the licensee must rectify within a "
            "stipulated timeframe. Repeated or serious non-conformances can lead to licence suspension or cancellation."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "BIS Surveillance and Post-Market Control",
            "section": "Surveillance",
            "url": "https://www.bis.gov.in/product-certification/isi-mark-scheme/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Compulsory Certification / QCO ───────────────────────────────────────
    {
        "text": (
            "Compulsory Certification under BIS: Under Section 16 of the BIS Act 2016, the Central "
            "Government can make BIS certification mandatory for any article or process. "
            "Products under compulsory certification must bear the BIS Standard Mark (ISI mark) before "
            "being sold in India. The mandatory list includes cement, steel, electric cables, electrical "
            "appliances (such as electric water heaters, immersion heaters, switches), toys, helmets, "
            "food products, and many others. Selling a notified product without BIS certification is "
            "a punishable offence under the BIS Act 2016."
        ),
        "metadata": {
            "source_type": "BIS_COMPULSORY",
            "authority": "BIS/Government of India",
            "title": "Compulsory Certification (Section 16, BIS Act 2016)",
            "section": "Compulsory Certification",
            "url": "https://www.bis.gov.in/product-certification/compulsory-certification/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "Quality Control Orders (QCO): The Central Government issues Quality Control Orders (QCOs) "
            "under the BIS Act 2016 (Section 16) and other laws to make compliance with specific Indian "
            "Standards mandatory for particular products. A QCO specifies: the product category covered, "
            "the applicable Indian Standard (IS number), the effective date, and any exceptions for "
            "export-only or prototype items. Once a QCO is in effect, manufacturers, importers, and "
            "traders must ensure their products are BIS certified to that standard. "
            "The Electrical Appliances for Domestic Water Heating Quality Control Order 2023 is one example."
        ),
        "metadata": {
            "source_type": "BIS_QCO",
            "authority": "Government of India/BIS",
            "title": "Quality Control Orders (QCO)",
            "section": "QCO Framework",
            "url": "https://www.bis.gov.in/product-certification/compulsory-certification/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Compulsory Registration Scheme (CRS) ─────────────────────────────────
    {
        "text": (
            "Compulsory Registration Scheme (CRS): BIS operates the CRS for electronics and IT products "
            "under the Electronics and Information Technology Goods (Requirements for Compulsory "
            "Registration) Order, 2012 (amended periodically). Under CRS, manufacturers/importers must "
            "test their products at a BIS-recognised lab and register on the BIS portal before selling "
            "in India. The CRS scheme covers products such as: LED lights, laptops, tablets, mobile phones, "
            "power banks, printers, scanners, CCTV cameras, and many others. CRS products must display "
            "the BIS Registration Number on the product/packaging."
        ),
        "metadata": {
            "source_type": "BIS_CRS",
            "authority": "BIS/Ministry of Electronics and IT",
            "title": "Compulsory Registration Scheme (CRS) — Electronics",
            "section": "CRS Overview",
            "url": "https://www.bis.gov.in/product-certification/compulsory-registration-scheme/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Indian Standards (IS) ─────────────────────────────────────────────────
    {
        "text": (
            "Indian Standards (IS): BIS formulates Indian Standards through Technical Committees (TC) "
            "comprising experts from industry, academia, consumers, government, and laboratories. "
            "Standards are developed using a consensus-based process aligned with ISO/IEC practices. "
            "Indian Standards are designated with the prefix 'IS' followed by a number (e.g., IS 302, IS 1367). "
            "Parts and sections may be appended (e.g., IS 302 Part 2 Section 21). "
            "Standards are periodically revised; the year of publication is noted (e.g., IS 302: 2008). "
            "BIS sells printed and digital copies of standards at www.bis.gov.in/standards/."
        ),
        "metadata": {
            "source_type": "BIS_STANDARDS",
            "authority": "BIS",
            "title": "Indian Standards (IS) — How they are developed",
            "section": "Standards Development",
            "url": "https://www.bis.gov.in/standards/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "IS 302 Standard — Household Electrical Appliances: IS 302 is an Indian Standard for "
            "Safety of Household and Similar Electrical Appliances. It is organised into Parts and "
            "Sections: Part 1 covers general requirements, Part 2 (Particular Requirements) has separate "
            "sections for different appliances. For example, IS 302 Part 2 Section 21 covers stationary "
            "storage-type electric water heaters, and IS 302 Part 2 Section 35 covers instantaneous "
            "water heaters (geysers). These standards specify construction, marking, testing, and "
            "performance requirements for the respective appliances."
        ),
        "metadata": {
            "source_type": "BIS_STANDARDS",
            "authority": "BIS",
            "title": "IS 302 — Household Electrical Appliances Safety Standards",
            "section": "IS 302 Overview",
            "url": "https://www.bis.gov.in/standards/",
            "chunk_method": "semantic",
            "is_number": "IS 302",
        },
    },
    {
        "text": (
            "IS 2082 — Electrical Appliances for Domestic Water Heating: IS 2082 is an Indian Standard "
            "covering electrical appliances used for domestic water heating. It specifies requirements "
            "for design, construction, performance, safety marking, and testing of such appliances. "
            "Products covered by IS 2082 and IS 302 are subject to BIS compulsory certification "
            "under the Electrical Appliances for Domestic Water Heating Quality Control Order 2023."
        ),
        "metadata": {
            "source_type": "BIS_STANDARDS",
            "authority": "BIS",
            "title": "IS 2082 — Domestic Water Heating Electrical Appliances",
            "section": "Standard Overview",
            "url": "https://www.bis.gov.in/standards/",
            "chunk_method": "semantic",
            "is_number": "IS 2082",
        },
    },
    {
        "text": (
            "IS 368 — Electric Water Heaters: IS 368 is an Indian Standard for electric water heaters. "
            "It specifies requirements for performance, safety, construction, and testing for electric "
            "storage water heaters. Alongside IS 302 and IS 2082, IS 368 forms part of the regulatory "
            "framework for electric water heaters in India under the QCO 2023."
        ),
        "metadata": {
            "source_type": "BIS_STANDARDS",
            "authority": "BIS",
            "title": "IS 368 — Electric Water Heaters",
            "section": "Standard Overview",
            "url": "https://www.bis.gov.in/standards/",
            "chunk_method": "semantic",
            "is_number": "IS 368",
        },
    },
    {
        "text": (
            "IS 17150 — Mini Domestic Water Heater for PNG: IS 17150:2019 is an Indian Standard for "
            "mini domestic water heaters designed for use with Piped Natural Gas (PNG). It covers "
            "specifications for design, construction, safety, testing, and performance of such appliances. "
            "Amendment No. 1 (December 2019) modified clause 1.1 to allow both CNG-filled cylinders and "
            "PNG as fuel sources."
        ),
        "metadata": {
            "source_type": "BIS_STANDARDS",
            "authority": "BIS",
            "title": "IS 17150:2019 — Mini Domestic Water Heater for PNG",
            "section": "Standard Overview",
            "url": "https://www.bis.gov.in/standards/",
            "chunk_method": "semantic",
            "is_number": "IS 17150",
        },
    },
    # ── Hallmarking ───────────────────────────────────────────────────────────
    {
        "text": (
            "BIS Hallmarking: BIS is the only agency in India authorised to operate the gold hallmarking "
            "scheme. Hallmarking is mandatory for gold jewellery and gold artefacts under the BIS "
            "(Hallmarking) Regulations, 2018. The Hallmark consists of: BIS mark, purity/fineness "
            "(e.g., 22K for 916, 18K for 750), and a 6-digit HUID (Hallmark Unique ID). "
            "Jewellers must register with BIS at an Assaying and Hallmarking Centre (AHC). "
            "From June 2021, hallmarking became compulsory in phases across India."
        ),
        "metadata": {
            "source_type": "BIS_HALLMARKING",
            "authority": "BIS",
            "title": "BIS Hallmarking — Gold Jewellery",
            "section": "Hallmarking Overview",
            "url": "https://www.bis.gov.in/hallmarking/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Labs and Testing ──────────────────────────────────────────────────────
    {
        "text": (
            "BIS Testing and Calibration Laboratories: BIS operates a network of testing and "
            "calibration laboratories across India. BIS also recognises third-party labs "
            "(BIS-Recognised Laboratories) for testing products under its certification schemes. "
            "For a product to receive BIS certification, test reports must come from either "
            "BIS own labs or BIS-recognised labs. The list of recognised labs is available "
            "on the BIS website. Laboratories are recognised for specific products and standards."
        ),
        "metadata": {
            "source_type": "BIS_LABS",
            "authority": "BIS",
            "title": "BIS Testing Laboratories and Recognition",
            "section": "Labs",
            "url": "https://www.bis.gov.in/laboratory-services/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Manak Online Portal ───────────────────────────────────────────────────
    {
        "text": (
            "Manak Online Portal: BIS operates the Manak Online portal (www.manakonline.in) for "
            "all digital interactions. Services available on Manak Online include: "
            "(1) New licence application for ISI mark. "
            "(2) Licence renewal. "
            "(3) Compulsory Registration Scheme (CRS) registration. "
            "(4) Hallmark registration for jewellers. "
            "(5) Foreign manufacturer licence (FMCS) application. "
            "(6) Tracking application status. "
            "(7) Downloading licence certificates. "
            "All manufacturers, importers, and jewellers must use the Manak Online portal for BIS-related transactions."
        ),
        "metadata": {
            "source_type": "BIS_PORTAL",
            "authority": "BIS",
            "title": "Manak Online — BIS Digital Services Portal",
            "section": "Portal Services",
            "url": "https://www.manakonline.in",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Fees ─────────────────────────────────────────────────────────────────
    {
        "text": (
            "BIS Certification Fees: BIS charges application and annual licence fees for product "
            "certification. Fees vary by product category, production capacity (turnover), and "
            "scheme type. The fee schedule is published in the BIS (Fees) Regulations and updated "
            "periodically. Fees include: (1) Application fee (non-refundable). (2) Annual licence fee. "
            "(3) Marking fee (per unit or per tonne, depending on product). "
            "(4) Testing charges for samples tested at BIS labs. "
            "Applicants should check the current fee schedule on the BIS website or Manak Online portal "
            "before submitting an application."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "BIS Certification Fees",
            "section": "Fees",
            "url": "https://www.bis.gov.in/product-certification/isi-mark-scheme/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Foreign Manufacturer Certification ───────────────────────────────────
    {
        "text": (
            "Foreign Manufacturer Certification Scheme (FMCS): BIS operates the Foreign Manufacturer "
            "Certification Scheme (FMCS) to certify products manufactured outside India. Foreign "
            "manufacturers who want to export their products to India under a mandatory BIS standard "
            "must apply under FMCS. The application is submitted online via the Manak Online portal. "
            "BIS conducts factory inspections outside India and requires samples to be tested at "
            "BIS-authorised labs (in India or abroad). FMCS licences are granted for specific products "
            "and manufacturing locations."
        ),
        "metadata": {
            "source_type": "BIS_CERTIFICATION",
            "authority": "BIS",
            "title": "Foreign Manufacturer Certification Scheme (FMCS)",
            "section": "Foreign Manufacturer Certification",
            "url": "https://www.bis.gov.in/product-certification/foreign-manufacturers-certification/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Consumer Awareness ────────────────────────────────────────────────────
    {
        "text": (
            "Verifying BIS Certification: Consumers and buyers can verify if a product is genuinely "
            "BIS certified by: (1) Checking the BIS website — Visit www.bis.gov.in and use the "
            "'License Verification' feature. (2) Using the BIS Care mobile app — search the product "
            "by licence number or scan the ISI mark. (3) Checking the Manak Online portal. "
            "A genuine BIS licence will show the manufacturer's name, factory address, "
            "applicable standard, and current validity status. Always verify before purchasing "
            "electrical appliances, helmets, or other safety-critical products."
        ),
        "metadata": {
            "source_type": "BIS_CONSUMER",
            "authority": "BIS",
            "title": "Verifying BIS Certification",
            "section": "Consumer Guidance",
            "url": "https://www.bis.gov.in/consumer-corner/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    {
        "text": (
            "Filing Complaints with BIS: Consumers can file complaints about sub-standard products "
            "or fake ISI marks directly with BIS. Methods: (1) Online: Visit www.bis.gov.in → "
            "Consumer Corner → Complaints. (2) BIS Care App: Report a product using the mobile app. "
            "(3) Email: grievances@bis.gov.in. (4) Visit the nearest BIS regional office. "
            "BIS investigates complaints, can conduct market raids, and may cancel licences "
            "of non-compliant manufacturers."
        ),
        "metadata": {
            "source_type": "BIS_CONSUMER",
            "authority": "BIS",
            "title": "Filing Consumer Complaints with BIS",
            "section": "Consumer Grievances",
            "url": "https://www.bis.gov.in/consumer-corner/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Management System Certification ──────────────────────────────────────
    {
        "text": (
            "BIS Management System Certification (MSC): Besides product certification, BIS also "
            "provides Management System Certification services. BIS offers certification against: "
            "ISO 9001 (Quality Management System), ISO 14001 (Environmental Management System), "
            "ISO 22000 (Food Safety Management System), ISO 45001 (Occupational Health and Safety), "
            "IS 15700 (Service Quality for Public Service Organisations), and others. "
            "These certifications are voluntary and demonstrate an organisation's commitment to "
            "internationally recognised management practices."
        ),
        "metadata": {
            "source_type": "BIS_MSC",
            "authority": "BIS",
            "title": "BIS Management System Certification (MSC)",
            "section": "MSC Overview",
            "url": "https://www.bis.gov.in/management-system-certification/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
    # ── Key Contacts ──────────────────────────────────────────────────────────
    {
        "text": (
            "BIS Contact and Offices: BIS headquarters is at Manak Bhavan, 9 Bahadur Shah Zafar Marg, "
            "New Delhi 110002. Phone: +91-11-23230131. Website: www.bis.gov.in. "
            "BIS has five regional offices: Northern (New Delhi), Eastern (Kolkata), "
            "Western (Mumbai), Southern (Chennai), and Central (Nagpur). "
            "There are also branch offices in cities like Ahmedabad, Bangalore, Bhopal, Bhubaneswar, "
            "Chandigarh, Coimbatore, Dehradun, Guwahati, Hyderabad, Jaipur, Jammu, Kochi, Lucknow, "
            "Patna, Pune, and Thiruvananthapuram."
        ),
        "metadata": {
            "source_type": "BIS_CONTACT",
            "authority": "BIS",
            "title": "BIS Offices and Contact Information",
            "section": "Contact",
            "url": "https://www.bis.gov.in/about-us/contact-us/",
            "chunk_method": "semantic",
            "is_number": None,
        },
    },
]


# ---------------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------------

def load_store() -> tuple[Any, dict, dict, list]:
    """Load existing FAISS index and pickle files."""
    import faiss
    index = faiss.read_index(str(INDEX_FILE))
    with open(META_FILE, "rb") as f:
        meta: dict = pickle.load(f)
    with open(DOCS_FILE, "rb") as f:
        docs: dict = pickle.load(f)
    with open(IDS_FILE, "rb") as f:
        ids: list = list(pickle.load(f))
    return index, meta, docs, ids


def embed_texts(texts: list[str], model_name: str) -> "np.ndarray":
    """Generate embeddings with L2 normalization (must match search logic)."""
    import numpy as np
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer(model_name)
    embeddings = model.encode(texts, convert_to_numpy=True, show_progress_bar=True).astype(np.float32)
    import faiss
    faiss.normalize_L2(embeddings)
    return embeddings


def check_duplicates(new_texts: list[str], existing_docs: dict) -> list[int]:
    """Return indices of new_texts that are not already in the store (first 200 chars match)."""
    existing_fingerprints = {str(v)[:200] for v in existing_docs.values()}
    to_add = []
    for i, t in enumerate(new_texts):
        if t[:200] not in existing_fingerprints:
            to_add.append(i)
        else:
            print(f"  [SKIP] Duplicate detected, skipping chunk {i}: {t[:60]}...")
    return to_add


def main():
    import numpy as np

    print(f"Loading existing vector store from: {VS_DIR}")
    if not INDEX_FILE.exists():
        print(f"ERROR: FAISS index not found at {INDEX_FILE}. Run this from backend/.")
        sys.exit(1)

    index, meta, docs, ids = load_store()
    print(f"Existing chunks: {index.ntotal}")

    texts = [c["text"] for c in BIS_KNOWLEDGE_CHUNKS]
    metas = [c["metadata"] for c in BIS_KNOWLEDGE_CHUNKS]

    # Deduplicate
    to_add_indices = check_duplicates(texts, docs)
    if not to_add_indices:
        print("No new chunks to add — all already present in the vector store.")
        return

    texts_to_add = [texts[i] for i in to_add_indices]
    metas_to_add = [metas[i] for i in to_add_indices]
    print(f"\nEmbedding {len(texts_to_add)} new chunks using {EMBEDDING_MODEL}...")
    embeddings = embed_texts(texts_to_add, EMBEDDING_MODEL)

    # Add to FAISS
    index.add(embeddings)

    # Generate UUIDs for new chunks
    new_ids = [str(uuid.uuid4()) for _ in texts_to_add]
    for uid, text, m in zip(new_ids, texts_to_add, metas_to_add):
        docs[uid] = text
        meta[uid] = m
        ids.append(uid)

    # Save updated store
    import faiss
    faiss.write_index(index, str(INDEX_FILE))
    with open(META_FILE, "wb") as f:
        pickle.dump(meta, f)
    with open(DOCS_FILE, "wb") as f:
        pickle.dump(docs, f)
    with open(IDS_FILE, "wb") as f:
        pickle.dump(ids, f)

    print(f"\nDone! Added {len(new_ids)} chunks.")
    print(f"Total chunks now: {index.ntotal}")
    print(f"New standard coverage: {sorted(set(m.get('is_number') or 'General' for m in metas_to_add))}")


if __name__ == "__main__":
    main()
