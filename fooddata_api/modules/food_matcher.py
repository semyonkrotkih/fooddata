import re
import spacy
import torch
from sentence_transformers import SentenceTransformer, util
import pyodbc

from contracts.fooddata_contracts import FoodData
from config import SQL_CONNECTION_STRING

nlp = spacy.load("da_core_news_sm")
model = SentenceTransformer('intfloat/multilingual-e5-small')

STOP_MODIFIERS = {
    "økologisk", "økologiske", "øko", "grov", "grove", "fin", "fine",
    "i vand", "i lage", "på dåse", "frost", "frosne", "frisk", "friske",
    "dansk", "danske", "hakket", "hakkede", "skåret", "hele"
}

def clean_food_name(text: str) -> str:
    text = text.lower().strip()
    
    # 1. Remove quantities/weights (e.g., "400g", "1 kg", "500 ml")
    text = re.sub(r'\b\d+\s*(g|kg|ml|cl|l|stk)\b', '', text)
    
    # 2. Remove explicit packaging/preparation phrases
    for phrase in STOP_MODIFIERS:
        text = re.sub(rf'\b{re.escape(phrase)}\b', '', text)
        
    # 3. Use Danish spaCy to strip remaining Adjectives (ADJ) & Brand Names (PROPN)
    # Note: Keep adjectives if removing them leaves nothing (e.g., "grønne ærter" -> if "grønne" is needed, keep it in an allowlist)
    doc = nlp(text)
    core_tokens = [
        token.text for token in doc 
        if token.pos_ not in {"ADJ", "PROPN", "PUNCT", "NUM"} and not token.is_stop
    ]
    
    cleaned = " ".join(core_tokens).strip()
    return cleaned if cleaned else text  # Fallback if everything was stripped

_pairs_cache = {"pairs": None, "cleaned_pairs": None, "db_embeddings": None}

def load_foods_from_db() -> list[FoodData]:
    with pyodbc.connect(SQL_CONNECTION_STRING) as conn:
        rows = conn.cursor().execute("SELECT [Id], [NameDanish] FROM [dbo].[Foods]").fetchall()
    return [FoodData(key=row.Id, value=row.NameDanish) for row in rows if row.NameDanish]

def get_pairs_and_embeddings():
    if _pairs_cache["pairs"] is not None:
        return _pairs_cache["pairs"], _pairs_cache["cleaned_pairs"], _pairs_cache["db_embeddings"]

    pairs = load_foods_from_db()
    cleaned_pairs = [FoodData(key=pair.key, value=clean_food_name(pair.value)) for pair in pairs]
    db_embeddings = model.encode([pair.value for pair in cleaned_pairs], convert_to_tensor=True, normalize_embeddings=True)

    _pairs_cache["pairs"] = pairs
    _pairs_cache["cleaned_pairs"] = cleaned_pairs
    _pairs_cache["db_embeddings"] = db_embeddings
    return pairs, cleaned_pairs, db_embeddings

def match_food(cleaned_pairs: list[FoodData], db_embeddings, query: str, threshold: float = 0.7, top_count: int = 5):
    cleaned_q = clean_food_name(query)
    query_emb = model.encode(f"query: {cleaned_q}", convert_to_tensor=True, normalize_embeddings=True)

    # Fast dot-product similarity (works for tens of thousands of rows in < 5ms)
    scores = util.cos_sim(query_emb, db_embeddings)[0]
    k = min(top_count, scores.shape[0])
    torch.set_num_threads(1)
    top_scores, top_indices = torch.topk(scores, k)

    matches = [
        (cleaned_pairs[idx.item()].key, score.item(), idx.item())
        for score, idx in zip(top_scores, top_indices)
        if score.item() >= threshold
    ]
    return matches, cleaned_q

def reset_pairs_cache():
    _pairs_cache["pairs"] = None
    _pairs_cache["cleaned_pairs"] = None
    _pairs_cache["db_embeddings"] = None