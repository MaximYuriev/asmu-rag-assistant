import random
import requests
from langchain_chroma import Chroma
from dotenv import load_dotenv
from src.core.rag.ingest import GigaChatEmbeddings  # Предполагается, что он возвращает корректную функцию эмбеддингов

# -------------------- Настройки --------------------
load_dotenv()

CHROMA_PATH = "src/core/rag/db_metadata_v5"

QUESTIONS = [
    "Что понимается под термином «гемоконтактные инфекции» в профессиональном риске медицинских работников?",
    # "Назовите основные биологические жидкости, представляющие наибольшую эпидемиологическую опасность в плане заражения ГКИ.",
    # "Какой из вирусов (ВГВ, ВГС, ВИЧ) является наиболее устойчивым во внешней среде и обладает наибольшей контагиозностью при профессиональном заражении?",
    # "Каковы основные пути профессионального инфицирования медработников ГКИ?",
    # "Что является основным методом профилактики профессионального инфицирования вирусным гепатитом В?",
    # "Каков алгоритм действий медработника при попадании крови или других биологических жидкостей пациента на кожные покровы?",
    # "Каков алгоритм действий медработника при попадании биологических жидкостей на слизистые оболочки (глаза, нос, рот)?",
    # "Что такое «Стандартные меры предосторожности» и какова их роль?",
    # "Что в соответствии с нормативными документами считается «аварийной ситуацией» на рабочем месте медработника?",
    # "Каковы первоочередные действия медработника непосредственно в момент получения травмы (укола, пореза)?",
    # "Какой основной документ регламентирует действия при аварийной ситуации в медицинской организации?",
    # "Какая информация должна быть немедленно установлена в отношении пациента, чьи биологические жидкости стали источником аварийной ситуации?",
    # "Каковы сроки проведения экстренной профилактики ВИЧ-инфекции после аварийной ситуации?",
    # "Каков алгоритм экстренной профилактики вирусного гепатита В для невакцинированного медработника?",
    # "Каков порядок диспансерного наблюдения за медработником, пострадавшим в аварийной ситуации с риском заражения ВИЧ?",
    # "Кто в медицинской организации несет ответственность за организацию профилактики профессионального инфицирования и расследование аварийных ситуаций?",
    # "Каков правовой статус медработника, заразившегося ГКИ на рабочем месте?",
    # "Каковы первоочередные действия медработника при попадании биологической жидкости на спец. одежду / обувь?",
]


# -------------------- Класс для GigaChat Lite (без system_prompt) --------------------
class GigaChatLiteLLM:
    def __init__(self):
        from src.core.rag.gigachat_auth import get_gigachat_token, GigaChatAuthError
        try:
            self.token = get_gigachat_token()
        except GigaChatAuthError as e:
            raise RuntimeError(f"[GigaChatAuthError] {e}")

        self.api_url = "https://gigachat.devices.sberbank.ru/api/v1/chat/completions"
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}"
        }

    def invoke(self, prompt: str, max_tokens: int = 256) -> str:
        payload = {
            "model": "GigaChat",
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0,
            "max_tokens": max_tokens
        }
        response = requests.post(self.api_url, headers=self.headers, json=payload, verify=False)
        if response.status_code != 200:
            raise RuntimeError(f"[GigaChat Error] {response.status_code}: {response.text}")
        return response.json()["choices"][0]["message"]["content"].strip()


# --- замените функцию is_substantive_answer на эту версию ---
def is_substantive_answer(question: str, user_answer: str, llm: GigaChatLiteLLM) -> dict:
    """
    Проверяет, является ли текст пользователя содержательным ответом.
    Возвращает: {"ok": bool, "label": str, "reason": str}
    Логика:
      1) Быстрые эвристики (бан-лист и минимальная длина).
      2) Доменные эвристики: пересечение содержательных токенов вопроса и ответа, а также allowlist доменных слов.
      3) LLM-классификация JSON; защитный парсинг меток (принимаем, если среди токенов есть 'ОТВЕТ').
    """
    import re, json

    txt = (user_answer or "").strip()
    low = txt.lower()
    if not txt:
        return {"ok": False, "label": "ПУСТО", "reason": "Пустой ответ."}

    meta_phrases = {
        "я правильно ответил", "я ответил правильно", "правильно ответил",
        "повтори вопрос", "что за вопрос", "ок", "окей", "ладно",
        "как скажешь", "не уверен", "затрудняюсь", "без комментариев"
    }
    # Мгновенный отсев явных мета-фраз
    if low in meta_phrases:
        return {"ok": False, "label": "МЕТА", "reason": "Мета-комментарий вместо ответа."}
    # Слишком короткие одно-/двухсловные реплики не считаем ответом
    if len(low.split()) < 3:
        return {"ok": False, "label": "МЕТА", "reason": "Слишком коротко для осмысленного ответа."}

    # Доменные эвристики: токены и список ключевых слов
    def to_tokens(s: str) -> set[str]:
        toks = {t for t in re.findall(r"[А-Яа-яA-Za-z0-9\-]+", s.lower()) if len(t) >= 3}
        stop = {"и", "или", "на", "по", "при", "с", "в", "о", "об", "для", "что", "как", "каков", "какие", "какой",
                "кто", "это", "тот", "так"}
        return {t for t in toks if t not in stop}

    q_tokens = to_tokens(question)
    a_tokens = to_tokens(txt)
    domain_allow = {"вирус", "гепатит", "вгв", "вгс", "вич", "контагиозн", "устойчив"}
    # Если есть пересечение содержательных токенов или доменные ключи — это, с высокой вероятностью, ответ
    if (q_tokens & a_tokens) or (a_tokens & domain_allow):
        # Сразу маркируем как «кандидат в ответ», но всё равно прогоняем LLM для консистентности
        candidate_answer = True
    else:
        candidate_answer = False

    prompt = f"""Ты — строгий валидатор формы ответа.
Определи, является ли ТЕКСТ ПОЛЬЗОВАТЕЛЯ содержательным ответом на ВОПРОС (краткий факт тоже считается ответом).
Верни строго JSON одной строкой:
{{"label":"ОТВЕТ|МЕТА|НЕ ПО ТЕМЕ|ПУСТО","explanation":"кратко почему"}}
Не добавляй другие слова и метки.

ВОПРОС:
\"\"\"{question}\"\"\"

ТЕКСТ ПОЛЬЗОВАТЕЛЯ:
\"\"\"{user_answer}\"\"\""""
    try:
        raw = llm.invoke(prompt, max_tokens=128)
    except Exception:
        # При сбое сети доверяем доменной эвристике
        if candidate_answer:
            return {"ok": True, "label": "ОТВЕТ", "reason": "Доменные ключи и пересечение токенов."}
        return {"ok": False, "label": "МЕТА", "reason": "Ошибка LLM при валидации формы ответа."}

    m = re.search(r"\{.*\}", raw, flags=re.S)
    label_text = raw.strip().upper() if not m else None
    if m:
        try:
            data = json.loads(m.group(0))
            label_text = str(data.get("label", "")).upper()
            explanation = str(data.get("explanation", "")).strip()
        except Exception:
            label_text = raw.strip().upper()
            explanation = "Некорректный JSON от LLM."
    else:
        explanation = "Нераспознанный формат метки."

    tokens = {t for t in re.split(r"[|,;\\s]+", label_text) if t}
    # Принимаем, если есть токен ОТВЕТ и нет явных негативных
    negative = {"ПУСТО", "МЕТА", "НЕПОТЕМЕ", "НЕ_ПО_ТЕМЕ", "OFFTOP"}
    is_answer = ("ОТВЕТ" in tokens) and tokens.isdisjoint(negative)

    # Если LLM говорит «МЕТА», но доменная эвристика за «ответ» — считаем ответом
    if not is_answer and candidate_answer:
        return {"ok": True, "label": "ОТВЕТ", "reason": "Краткий предметный ответ по доменным ключам."}

    if is_answer:
        return {"ok": True, "label": "ОТВЕТ", "reason": explanation or "Распознан содержательный ответ."}

    # Явные классы отказа
    if "ПУСТО" in tokens:
        return {"ok": False, "label": "ПУСТО", "reason": explanation or "Пустой или формальный ответ."}
    if "МЕТА" in tokens:
        return {"ok": False, "label": "МЕТА", "reason": explanation or "Мета-комментарий вместо ответа."}
    if "НЕПОТЕМЕ" in tokens or "НЕ_ПО_ТЕМЕ" in tokens:
        return {"ok": False, "label": "НЕ ПО ТЕМЕ", "reason": explanation or "Не отвечает на вопрос."}

    # Последний фолбэк
    return {"ok": False, "label": "МЕТА", "reason": explanation or "Нераспознанный формат метки."}


# -------------------- Вспомогательные функции --------------------
def extract_assertions(text: str, llm: GigaChatLiteLLM) -> list[str]:
    """Разбивает ответ пользователя на отдельные утверждения."""
    prompt = f"""Разбей следующий текст на отдельные, независимые утверждения (факты, действия, рекомендации). Каждое утверждение должно быть законченным и самодостаточным. Выведи каждое с новой строки, без нумерации и пояснений.

Текст:
{text}"""
    response = llm.invoke(prompt, max_tokens=512)
    claims = [line.strip() for line in response.splitlines() if line.strip()]
    return claims if claims else [text]


def decompose_question(question: str, llm: GigaChatLiteLLM) -> list[str]:
    """Разбивает сложный вопрос на подзапросы."""
    prompt = f"""Разбей следующий вопрос на 1–4 более простых и конкретных подвопроса, которые охватывают все аспекты исходного вопроса. Выведи каждый подвопрос с новой строки, без нумерации и пояснений.

Вопрос:
{question}"""
    response = llm.invoke(prompt, max_tokens=256)
    subquestions = [line.strip() for line in response.splitlines() if line.strip()]
    return subquestions if subquestions else [question]


def rerank_chunks(question: str, chunks: list, llm: GigaChatLiteLLM, top_k: int = 5) -> list:
    """Оставляет только релевантные чанки по решению LLM."""
    relevant = []
    for chunk in chunks:
        prompt = f"""ВОПРОС: {question}
ЧАНК: {chunk.page_content}
Насколько этот чанк релевантен вопросу? Ответь одним словом: "да" или "нет"."""
        try:
            resp = llm.invoke(prompt, max_tokens=5)
            if resp.lower() == "да":
                relevant.append(chunk)
                if len(relevant) >= top_k:
                    break
        except Exception:
            continue
    return relevant


# -------------------- Основная логика проверки --------------------
def answer_question(
        question: str,
        answer: str,
        model: GigaChatLiteLLM,
        use_assertion_splitting: bool = False,
        use_query_decomposition: bool = False,
        use_reranking: bool = False,
        initial_k: int = 10,
        final_k: int = 5
) -> bool | None:
    embedding_function = GigaChatEmbeddings()
    db = Chroma(persist_directory=CHROMA_PATH, embedding_function=embedding_function)

    # 1. Декомпозиция вопроса (если включена)
    search_queries = decompose_question(question, model) if use_query_decomposition else [question]

    # 2. Поиск по всем подзапросам
    all_chunks = []
    seen = set()
    for q in search_queries:
        results = db.similarity_search(q, k=initial_k)
        for doc in results:
            key = (doc.page_content or "").strip()
            if key and key not in seen:
                seen.add(key)
                all_chunks.append(doc)

    # 3. Re-ranking (если включён)
    if use_reranking and all_chunks:
        all_chunks = rerank_chunks(question, all_chunks, model, top_k=final_k)

    if not all_chunks:
        print("⚠️ Не найдено релевантных нормативных фрагментов. Ответ не может быть проверен.")
        return

    context = "\n\n".join([doc.page_content for doc in all_chunks])

    # 3.5. Проверка формы ответа (мягкий шлюз, НЕ прерываем пайплайн)
    shape = is_substantive_answer(question, answer, model)

    if not shape["ok"]:
        return False

    # 4. Извлечение утверждений из ответа
    if use_assertion_splitting and len(answer.split()) > 15:
        assertions = extract_assertions(answer, model)
    else:
        assertions = [answer]

    # 5. Проверка каждого утверждения
    all_correct = True
    for assertion in assertions:
        # локальная отсечка явных мета-фраз
        if assertion.strip().lower() in {"я правильно ответил"}:
            is_correct = False
        else:
            prompt = f"""КОНТЕКСТ:
    {context}

    ВОПРОС:
    {question}

    ОТВЕТ ПОЛЬЗОВАТЕЛЯ:
    {assertion}

    Соответствует ли ответ пользователя информации из КОНТЕКСТА? Ответь строго одним словом: "да" или "нет"."""
            try:
                response = model.invoke(prompt, max_tokens=10)
                is_correct = response.strip().lower() == "да"
            except Exception as e:
                print(f"Ошибка при проверке утверждения: {e}")
                is_correct = False

        if not is_correct:
            all_correct = False
            break

    # 6. Итоговый вердикт: содержательная проверка главнее формы
    return all_correct
