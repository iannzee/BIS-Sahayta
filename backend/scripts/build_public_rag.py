import hashlib
import json
import pickle
import sys
from pathlib import Path

import fitz
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


BACKEND_DIR = Path(__file__).resolve().parent.parent
SOURCE_DIR = BACKEND_DIR / "storage" / "public_documents"
OUTPUT_DIR = BACKEND_DIR / "storage" / "vectorstore"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def chunks(text: str, size: int = 900, overlap: int = 120):
    text = " ".join(text.replace("\r", " ").split())
    if not text:
        return
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        yield text[start:end]
        if end == len(text):
            break
        start = end - overlap


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    documents = {}
    metadata = {}
    manifest = []

    for pdf_path in sorted(SOURCE_DIR.glob("*.pdf")):
        pdf = fitz.open(pdf_path)
        page_text = []
        for page_number, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()
            if text:
                page_text.append((page_number, text))

        if not page_text:
            manifest.append({
                "filename": pdf_path.name,
                "status": "ocr_required",
                "reason": "No extractable text found",
            })
            continue

        sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        source_url = "https://www.bis.gov.in/"
        if pdf_path.name == "BIS-SILVER-JUBILEE.pdf":
            source_url = "https://www.bis.gov.in/"

        indexed_chunks = 0
        for page_number, text in page_text:
            for chunk_index, chunk_text in enumerate(chunks(text)):
                document_id = f"{sha256[:12]}-{page_number}-{chunk_index}"
                documents[document_id] = chunk_text
                metadata[document_id] = {
                    "document_id": document_id,
                    "title": pdf_path.stem.replace("-", " "),
                    "filename": pdf_path.name,
                    "page": page_number,
                    "page_number": page_number,
                    "url": source_url,
                    "source_type": "public_bis_pdf",
                }
                indexed_chunks += 1

        manifest.append({
            "filename": pdf_path.name,
            "status": "indexed",
            "sha256": sha256,
            "url": source_url,
            "pages": pdf.page_count,
            "indexed_chunks": indexed_chunks,
        })

    if not documents:
        raise SystemExit("No extractable text was found; RAG index was not created.")

    model = SentenceTransformer(MODEL_NAME)
    ids = list(documents)
    embeddings = model.encode([documents[id_] for id_ in ids], convert_to_numpy=True).astype(np.float32)
    faiss.normalize_L2(embeddings)

    index = faiss.IndexFlatIP(embeddings.shape[1])
    index.add(embeddings)

    faiss.write_index(index, str(OUTPUT_DIR / "bis_documents.index"))
    with open(OUTPUT_DIR / "bis_documents_documents.pkl", "wb") as f:
        pickle.dump(documents, f)
    with open(OUTPUT_DIR / "bis_documents_metadata.pkl", "wb") as f:
        pickle.dump(metadata, f)
    with open(OUTPUT_DIR / "bis_documents_ids.pkl", "wb") as f:
        pickle.dump(ids, f)
    (OUTPUT_DIR / "public_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(json.dumps({"indexed_chunks": len(documents), "manifest": manifest}, indent=2))


if __name__ == "__main__":
    main()
