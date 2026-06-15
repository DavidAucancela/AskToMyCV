import re
from typing import List
from dataclasses import dataclass
import tiktoken


@dataclass
class Chunk:
    text: str
    metadata: dict
    token_count: int


def count_tokens(text: str, model: str = "text-embedding-3-small") -> int:
    try:
        enc = tiktoken.encoding_for_model(model)
    except KeyError:
        enc = tiktoken.get_encoding("cl100k_base")
    return len(enc.encode(text))


def chunk_text(
    text: str,
    source: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
) -> List[Chunk]:
    """
    Split text into overlapping chunks by sentences, respecting token limits.
    """
    # Normalize whitespace
    text = re.sub(r'\n{3,}', '\n\n', text.strip())

    # Split into sentences (simple heuristic)
    sentences = re.split(r'(?<=[.!?])\s+', text)

    chunks: List[Chunk] = []
    current_sentences: List[str] = []
    current_tokens = 0
    chunk_index = 0

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        sentence_tokens = count_tokens(sentence)

        # If a single sentence exceeds chunk_size, force-split by words
        if sentence_tokens > chunk_size:
            words = sentence.split()
            temp = []
            temp_tokens = 0
            for word in words:
                wt = count_tokens(word)
                if temp_tokens + wt > chunk_size and temp:
                    chunk_text_str = " ".join(temp)
                    chunks.append(Chunk(
                        text=chunk_text_str,
                        metadata={"source": source, "chunk_index": chunk_index},
                        token_count=temp_tokens,
                    ))
                    chunk_index += 1
                    temp = temp[-chunk_overlap:] if chunk_overlap else []
                    temp_tokens = count_tokens(" ".join(temp))
                temp.append(word)
                temp_tokens += wt
            if temp:
                chunk_text_str = " ".join(temp)
                chunks.append(Chunk(
                    text=chunk_text_str,
                    metadata={"source": source, "chunk_index": chunk_index},
                    token_count=count_tokens(chunk_text_str),
                ))
                chunk_index += 1
            continue

        if current_tokens + sentence_tokens > chunk_size and current_sentences:
            chunk_text_str = " ".join(current_sentences)
            chunks.append(Chunk(
                text=chunk_text_str,
                metadata={"source": source, "chunk_index": chunk_index},
                token_count=current_tokens,
            ))
            chunk_index += 1

            # Keep overlap
            overlap_sentences = []
            overlap_tokens = 0
            for s in reversed(current_sentences):
                st = count_tokens(s)
                if overlap_tokens + st <= chunk_overlap:
                    overlap_sentences.insert(0, s)
                    overlap_tokens += st
                else:
                    break
            current_sentences = overlap_sentences
            current_tokens = overlap_tokens

        current_sentences.append(sentence)
        current_tokens += sentence_tokens

    if current_sentences:
        chunk_text_str = " ".join(current_sentences)
        chunks.append(Chunk(
            text=chunk_text_str,
            metadata={"source": source, "chunk_index": chunk_index},
            token_count=current_tokens,
        ))

    return chunks


def extract_text_from_file(file_path: str) -> str:
    """Extract plain text from .txt, .pdf, or .docx files."""
    if file_path.endswith(".txt"):
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    elif file_path.endswith(".pdf"):
        try:
            import PyPDF2
            text_parts = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    text_parts.append(page.extract_text() or "")
            return "\n".join(text_parts)
        except ImportError:
            raise RuntimeError("PyPDF2 not installed. Run: pip install PyPDF2")

    elif file_path.endswith(".docx"):
        try:
            from docx import Document
            doc = Document(file_path)
            return "\n".join(p.text for p in doc.paragraphs)
        except ImportError:
            raise RuntimeError("python-docx not installed. Run: pip install python-docx")

    else:
        raise ValueError(f"Unsupported file type: {file_path}")
