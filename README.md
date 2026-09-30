# 🇮🇳 BIS Sahayta — AI-Powered Intelligent Assistant for Indian Standards & BIS Services

> **Smart India Hackathon 2026 | Problem Statement ID: 26107**
> ![Team Legion VI Logo](<img width="2000" height="2000" alt="1" src="https://github.com/user-attachments/assets/962e5ae7-24db-4e1e-ab49-21c44fed1bc2" />
)
> Ministry of Consumer Affairs, Food & Public Distribution | Department of Consumer Affairs (DoCA)
> Category: Software | Theme: Smart Automation

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Problem Statement](#-problem-statement)
- [Our Solution](#-our-solution)
- [Key Features](#-key-features)
- [System Architecture](#-system-architecture)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Getting Started](#-getting-started)
- [Environment Variables](#-environment-variables)
- [Team](#-team)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🌟 Overview

**BIS Sahayta** is an AI-powered conversational assistant that provides instant, accurate, and source-backed information related to Indian Standards (IS) and Bureau of Indian Standards (BIS) services. Built using Retrieval-Augmented Generation (RAG), every response is grounded in official BIS documents — no hallucinations, just verified answers with citations.

Whether you're an MSME trying to understand certification requirements, a consumer verifying a hallmark, or a student researching standards — BIS Saathi answers in plain language, in your language.

---

## ❗ Problem Statement

The Bureau of Indian Standards maintains **20,000+ Indian Standards** across sectors and offers services such as product certification, hallmarking, lab recognition, and consumer affairs. However:

- Information is scattered across **multiple PDFs, portals, and circulars**
- **MSMEs and startups** struggle to identify which IS standard applies to their product
- **Consumers** can't easily verify hallmarking or understand their rights
- **No multilingual access** — most small businesses aren't English-fluent
- Searching through documents is **time-consuming and technically demanding**

---

## 💡 Our Solution

BIS Sahayta uses a **RAG (Retrieval-Augmented Generation)** pipeline to:

1. Accept user queries in **natural language** (text or voice)
2. **Detect intent** (standard lookup, certification guidance, hallmarking, lab finder, etc.)
3. **Retrieve** the most relevant chunks from our BIS knowledge base
4. **Generate** accurate, cited responses using an LLM
5. **Respond in the user's preferred Indian language**

```
User Query → Language Detection → Intent Classification
         → Vector Search (FAISS) → LLM Generation
         → Cited Response in User's Language
```

---
## Tech Stack
 
| Layer | Technology |
|-------|------------|
| Frontend | React, HTML5, CSS3, JavaScript |
| Backend | Python, FastAPI |
| LLM | Llama 3, served locally via Ollama |
| Retrieval | FAISS (Facebook AI Similarity Search) |
 
### Frontend
- **React** for the chat interface (session handling, message history, example-question chips, source citations)
- **HTML / CSS / JavaScript** for markup, styling and client-side logic
### Backend
- **Python** as the core language for the RAG pipeline
- **FastAPI** for the API layer between the UI and the retrieval/LLM components
### AI / LLM
- **Llama 3** for answer generation from retrieved context
- **Ollama** as the local inference runtime, so no external LLM API is required
### Data / RAG
- **FAISS** for vector similarity search over indexed BIS documents
- Retrieval-Augmented Generation flow: **Ask → Retrieve → Understand → Cite**
## System Architecture
 
```mermaid
flowchart LR
    subgraph Users
        M[Manufacturer]
        C[Retail Consumer]
        S[BIS Staff]
    end
 
    subgraph Frontend["Frontend (React)"]
        G["Guide Me<br/>product questions → BIS roadmap report"]
        U["Upload files<br/>documents, images"]
        CH["Multilingual chat assistant"]
    end
 
    subgraph Backend["Backend (Python + FastAPI)"]
        RAG["RAG layer<br/>Understand → Retrieve → Generate → Cite"]
    end
 
    DB[("BIS data<br/>standards, labs, QCOs")]
    LLM["Llama 3<br/>via Ollama"]
    VS[("FAISS<br/>vector index")]
 
    M & C & S --> CH
    G -->|continue to chat| CH
    U --> CH
    CH --> RAG
    RAG <--> VS
    VS --- DB
    RAG <--> LLM
    RAG -->|cited answer| CH
```
 
### Request Flow
1. **Ask:** the user submits a question in natural language through the chat UI, or first completes the **Guide Me** questionnaire and continues to chat.
2. **Retrieve:** the FastAPI backend queries the FAISS index for the most relevant BIS excerpts.
3. **Understand / Generate:** the retrieved excerpts are passed as context to Llama 3 (Ollama), which writes the answer.
4. **Cite:** the response is returned with IS-number and page-level source references.
### Capabilities Exposed to Users
- Ask questions about BIS standards
- Find standards
- Certification scheme and process information
- Hallmarking guide
- Find labs
- Multilingual interaction
- Guide Me: product questions → personalised BIS roadmap report (extra feature)
- File upload: documents and images (extra feature)
### Components
 
| Component | Role |
|-----------|------|
| Chat assistant (React) | Multilingual UI, session history, example questions, cited source display |
| Guide Me (React) | Structured questions about the user's product, produces a BIS roadmap report |
| RAG layer (FastAPI) | Orchestrates understanding, retrieval, generation and citation |
| BIS data store | Standards, labs, QCOs and related BIS documents |
| FAISS index | Vector search over the BIS data |
| Llama 3 (Ollama) | Local answer generation |
 
## Design Notes
- **Fully offline / air-gapped:** every component runs locally with no external API dependency.
- **Modular:** frontend, retrieval and LLM layers can be swapped or upgraded independently.
- **Grounded answers:** responses are generated from retrieved BIS excerpts and returned with IS-number and page-level source references.
- **Users served:** manufacturers, retail consumers and BIS staff through a single interface.
## Project Structure
 
```
bis-sahayta/
├── frontend/                     # React app
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   │   ├── ChatWindow.jsx        # message list, input, example questions
│   │   │   ├── SourceCard.jsx        # IS number / page citations
│   │   │   ├── GuideMe.jsx           # product questionnaire → roadmap report
│   │   │   ├── FileUpload.jsx        # document / image upload
│   │   │   └── LanguageSelector.jsx
│   │   ├── services/
│   │   │   └── api.js                # calls to the FastAPI backend
│   │   ├── App.jsx
│   │   └── index.js
│   └── package.json
│
├── backend/                      # Python + FastAPI
│   ├── app/
│   │   ├── main.py                   # FastAPI entry point
│   │   ├── api/
│   │   │   ├── chat.py               # chat endpoint
│   │   │   ├── guide.py              # Guide Me endpoint
│   │   │   └── upload.py             # file upload endpoint
│   │   ├── rag/
│   │   │   ├── retriever.py          # FAISS search
│   │   │   ├── generator.py          # Llama 3 (Ollama) calls
│   │   │   ├── prompts.py            # prompt templates
│   │   │   └── citations.py          # maps excerpts to IS number + page
│   │   ├── memory/
│   │   │   └── session.py            # conversation history per session
│   │   └── config.py
│   └── requirements.txt
│
├── ingestion/                    # offline pipeline: BIS docs → FAISS index
│   ├── parse_documents.py
│   ├── chunk.py
│   ├── embed.py
│   └── build_index.py
│
├── data/
│   ├── raw/                          # source BIS documents
│   ├── processed/                    # chunks + metadata
│   └── faiss_index/                  # generated vector index
│
├── docs/                         # diagrams, screenshots
└── README.md
```
 
### Directory Roles
 
| Directory | Purpose |
|-----------|---------|
| `frontend/` | React chat UI, Guide Me flow, upload and language controls |
| `backend/app/api/` | FastAPI route handlers |
| `backend/app/rag/` | Retrieval, generation, prompts and citation logic |
| `backend/app/memory/` | Per-session conversation memory for follow-up questions |
| `ingestion/` | Offline scripts that parse, chunk, embed and index BIS documents |
| `data/` | Raw documents, processed chunks and the FAISS index |
 
## ✨ Key Features

| Feature | Description |
|---|---|
| 📖 **Standard Lookup** | Find applicable Indian Standards by product description |
| 🏆 **Certification Guidance** | Step-by-step guidance on ISI, CRS, FMCS, and other BIS schemes |
| 🥇 **Hallmarking Info** | Explain BIS hallmarking process and how to verify jewellery |
| 🔬 **Lab Finder** | Locate BIS-recognized testing laboratories by state and sector |
| 📜 **Source Citations** | Every answer cites the specific IS standard, clause, and document |
| 🌐 **Multilingual Support** | Supports 10+ Indian languages via IndicTrans2 |
| 💬 **WhatsApp Bot** | Accessible via WhatsApp for MSME and rural outreach |
| 🛡️ **Zero Hallucination** | Responses generated only from verified BIS documents |

---


## 🚀 Getting Started

### Prerequisites

- Python 3.11+
- Node.js 18+
- Git
- Docker (optional)

### 1. Clone the Repository

```bash
git clone https://github.com/iannzee/bis-saathi.git
cd bis-saathi
```

### 2. Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate        # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Build the Knowledge Base

```bash
cd ml/data_pipeline
python scraper.py               # Download BIS PDFs
python pdf_extractor.py         # Extract text from PDFs
python chunker.py               # Chunk text with metadata

cd ../embeddings
python embed_documents.py       # Generate FAISS vector index
```

### 4. Run the Backend

```bash
cd backend
uvicorn main:app --reload --port 8000
```

API will be live at: `http://localhost:8000`
Swagger docs at: `http://localhost:8000/docs`

### 5. Frontend Setup

```bash
cd frontend
npm install
npm start
```

Frontend will be live at: `http://localhost:3000`

### 6. Docker (Full Stack)

```bash
# From root directory
docker-compose up --build
```

---

## 👥 Team

**Team Name:**LEGION IV**
**SIH 2026 | PS ID26107**

| Name | Role | Responsibilities |
|---|---|---|
| **Ziyan** | 👑 Team Leader | Architecture, Coordination, Pitch |
| *Ameen* | 🤖 ML Engineer | RAG Pipeline, Embeddings, FAISS |
| *Nayef* | ⚙️ Backend Developer | FastAPI, Intent Classifier, API |
| *Masooma* | 🎨 Frontend Developer | React UI, Lab Finder, UX |
| *Najma* | 📊 Data Engineer | BIS Scraping, PDF Processing, Chunking |
| *Faizan* | 🎤 Presenter | Pitch Deck, Demo Video, Documentation |

---


---

## 🤝 Contributing

We follow **Git Flow** for this project.

```bash
# Always branch from dev
git checkout dev
git pull origin dev
git checkout -b feat/your-feature-name

# After work is done
git add .
git commit -m "feat: your descriptive commit message"
git push origin feat/your-feature-name

# Open a Pull Request → dev
# Never push directly to main
```

### Commit Message Convention

```
feat:     New feature
fix:      Bug fix
docs:     Documentation update
data:     Data pipeline changes
ml:       ML model or pipeline changes
refactor: Code refactoring
test:     Adding tests
```

---

## 📚 Data Sources

All knowledge base documents are sourced from official BIS channels:

- [BIS Official Website](https://www.bis.gov.in)
- [BISLINEt — Standards Database](https://www.bisnet.bis.gov.in)
- [MANAK Online Portal](https://www.manakonline.in)
- BIS Certification Scheme PDFs (ISI, CRS, FMCS, Hallmarking)
- Indian Standards (publicly available excerpts)
- BIS Consumer Affairs FAQs

---

## ⚖️ License

This project is built for **Smart India Hackathon 2026** under the problem statement by the **Ministry of Consumer Affairs, Food & Public Distribution**.

All BIS documents and Indian Standards referenced are the intellectual property of the **Bureau of Indian Standards**.

---

## 🙏 Acknowledgements

- **Bureau of Indian Standards (BIS)** for making standards accessible
- **IIT Madras** for the IndicTrans2 translation model
- **Smart India Hackathon 2026** organizing committee
- **Ministry of Consumer Affairs** for defining this critical problem

---

<div align="center">

**Built with ❤️ for India's 6.3 Crore MSMEs**

*Making Indian Standards accessible to every Indian*

</div>
