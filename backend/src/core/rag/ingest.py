import hashlib
import os
import shutil
import re
import requests
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_community.vectorstores import Chroma
from dotenv import load_dotenv

# Импорт токена из файла авторизации
from src.core.rag.gigachat_auth import get_gigachat_token, GigaChatAuthError

load_dotenv()

CHROMA_PATH = "db_metadata_v5"
DATA_PATH = "knowledge_base"  # Папка с MD файлами
global_unique_hashes = set()


# -------------------- GigaChat Embeddings --------------------
class GigaChatEmbeddings:
    """
    Класс для генерации эмбеддингов через GigaChat API.
    Использует токен, полученный через get_gigachat_token().
    """

    def __init__(self):
        try:
            self.token = get_gigachat_token()
        except GigaChatAuthError as e:
            raise RuntimeError(f"[GigaChatAuthError] {e}")

        self.api_url = "https://gigachat.devices.sberbank.ru/api/v1/embeddings"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}"
        }

    def embed_query(self, text: str):
        """Создание эмбеддинга для одного текста"""
        payload = {"model": "Embeddings", "input": text}
        response = requests.post(self.api_url, headers=self.headers, json=payload, verify=False)

        if response.status_code != 200:
            raise RuntimeError(f"[GigaChat Error] {response.status_code}: {response.text}")

        return response.json()["data"][0]["embedding"]

    def embed_documents(self, texts: list[str], batch_size: int = 8):
        """Создание эмбеддингов для списка текстов с батчингом"""
        all_embeddings = []

        # Ограничение на максимальное количество токенов (безопасный запас)
        MAX_TOKENS = 500

        # Разбиваем каждый текст на безопасные куски
        safe_texts = []
        for t in texts:
            if len(t) > MAX_TOKENS:
                # делим по MAX_TOKENS
                for i in range(0, len(t), MAX_TOKENS):
                    safe_texts.append(t[i:i+MAX_TOKENS])
            else:
                safe_texts.append(t)

        # Батчинг
        for i in range(0, len(safe_texts), batch_size):
            batch = safe_texts[i:i + batch_size]
            payload = {"model": "Embeddings", "input": batch}
            response = requests.post(self.api_url, headers=self.headers, json=payload, verify=False)

            if response.status_code != 200:
                raise RuntimeError(f"[GigaChat Error] {response.status_code}: {response.text}")

            all_embeddings.extend([item["embedding"] for item in response.json()["data"]])

        return all_embeddings


# -------------------- Загрузка и обработка документов --------------------
def walk_through_files(path, file_extension='.md'):
    """Обходит все файлы в папке knowledge_base"""
    for dir_path, dir_names, filenames in os.walk(path):
        for filename in filenames:
            if filename.endswith(file_extension):
                yield os.path.join(dir_path, filename)


def load_documents():
    """Загружает все Markdown-документы"""
    documents = []
    for file_path in walk_through_files(DATA_PATH, '.md'):
        try:
            print(f"[INFO] Загрузка {file_path}")
            loader = TextLoader(file_path, encoding="utf-8")
            md_pages = loader.load()
            documents.extend(md_pages)
        except Exception as e:
            print(f"[ERROR] Не удалось загрузить {file_path}: {e}")
    return documents


def normalize_text(text):
    """Нормализует текст для хеширования"""
    text = re.sub(r'\s+', ' ', text)
    return re.sub(r'[^\w]', '', text.lower())


def hash_text(text):
    """Создает хеш для дедупликации"""
    normalized = normalize_text(text)
    return hashlib.sha256(normalized.encode()).hexdigest()


# -------------------- Разделение текста --------------------
def split_text(documents: list[Document]):
    """
    Делит документы на чанки фиксированной длины.
    Оптимально для GigaChat Lite: chunk_size=450, overlap=50
    """
    chunks = []

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=450,
        chunk_overlap=50,
        separators=['\n## ', '\n\n', '\n', ' ']
    )

    for doc in documents:
        try:
            new_doc = Document(page_content=doc.page_content, metadata=doc.metadata.copy())
            doc_chunks = splitter.split_documents([new_doc])

            for chunk in doc_chunks:
                if not chunk.page_content.strip():
                    continue

                chunk_hash = hash_text(chunk.page_content)
                if chunk_hash not in global_unique_hashes:
                    global_unique_hashes.add(chunk_hash)
                    chunks.append(chunk)

        except Exception as e:
            print(f"[ERROR] Ошибка при разделении документа: {e}")

    print(f"[INFO] Разделено {len(documents)} документов на {len(chunks)} уникальных чанков.")
    return chunks


# -------------------- Сохранение в Chroma --------------------
def save_to_chroma(chunks: list[Document]):
    """Сохраняет чанки в Chroma с эмбеддингами GigaChat"""
    if os.path.exists(CHROMA_PATH):
        shutil.rmtree(CHROMA_PATH)

    os.makedirs(CHROMA_PATH)

    try:
        embedding_function = GigaChatEmbeddings()
        db = Chroma.from_documents(
            documents=chunks,
            embedding=embedding_function,
            persist_directory=CHROMA_PATH,
            collection_metadata={"hnsw:space": "cosine"}
        )
        db.persist()
        print(f"[SUCCESS] Сохранено {len(chunks)} чанков в {CHROMA_PATH}")
    except Exception as e:
        print(f"[ERROR] Не удалось сохранить в Chroma: {e}")
        raise


# -------------------- Главная функция --------------------
def generate_data_store():
    """Главный цикл: загрузка, разбиение, сохранение"""
    documents = load_documents()
    if not documents:
        print("[WARN] Не найдено документов!")
        return

    print(f"[INFO] Загружено {len(documents)} файлов.")
    chunks = split_text(documents)
    save_to_chroma(chunks)


if __name__ == "__main__":
    generate_data_store()