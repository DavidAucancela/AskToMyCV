"""
Script de ingesta inicial del CV real.
Ejecutar una sola vez desde el directorio backend/:
    python load_cv.py
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

from rag.chunker import chunk_text, extract_text_from_file
from rag.vector_store import add_chunks, list_sources, delete_source

CV_FILE = "documents/CV-DavidAucancela.txt"
SAMPLE_FILE = "sample_cv.txt"


def main():
    # Eliminar documento de muestra si existe
    sources = list_sources()
    if SAMPLE_FILE in sources:
        deleted = delete_source(SAMPLE_FILE)
        print(f"Eliminado documento de muestra '{SAMPLE_FILE}': {deleted} chunks borrados.")

    # Verificar que el CV real existe
    if not os.path.exists(CV_FILE):
        print(f"Error: no se encontró '{CV_FILE}'")
        sys.exit(1)

    # Eliminar versión anterior del CV real si ya estaba cargada
    cv_name = os.path.basename(CV_FILE)
    if cv_name in sources:
        deleted = delete_source(cv_name)
        print(f"Versión anterior de '{cv_name}' eliminada: {deleted} chunks borrados.")

    # Ingestar el CV real
    text = extract_text_from_file(CV_FILE)
    if not text.strip():
        print("Error: el archivo de CV está vacío.")
        sys.exit(1)

    import uuid
    chunks = chunk_text(text, source=cv_name, chunk_size=400, chunk_overlap=40)
    count = add_chunks(chunks, source_id=str(uuid.uuid4()))
    print(f"CV '{cv_name}' ingresado exitosamente: {count} chunks en ChromaDB.")

    # Mostrar fuentes actuales
    current = list_sources()
    print(f"\nFuentes en ChromaDB: {current}")


if __name__ == "__main__":
    main()
