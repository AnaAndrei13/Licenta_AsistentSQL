import json
import random
import re
from pathlib import Path

import pandas as pd
from datasets import Dataset, DatasetDict
from transformers import AutoTokenizer
from difflib import SequenceMatcher
from deep_translator import GoogleTranslator
from sentence_transformers import SentenceTransformer, util


STOPWORDS_EN = {"the", "a", "an", "of", "in", "is", "are", "was", "were",
                "find", "get", "show", "list", "what", "which",
                "number", "each", "every", "whose", "than", "more",
                "less", "most", "least", "with", "and", "or", "not", "from",
                "where", "has", "who", "give", "me", "their", "its",
                "that", "this", "those", "these", "for", "by", "to", "do"}

STOPWORDS_RO = {"care", "sunt", "este","din", "de", "la", "cu", "și", "sau", "nu", 
                "puțin", "aflați", "găsiți", "toate", "toți", "fiecare", "arătați",
                "enumerați", "după", "al", "ai", "unui", "unei", "care"}

RO_EN_DICT = {
    "publicatie": "publication",
    "domeniu": "domain",
    "cuvant": "keyword",
    "oras": "city",
    "profesor": "faculty",
    "facultate": "faculty",
    "avion": "aircraft",
    "avioane": "aircraft",
    "cursa": "match",    
    "cladir": "building",     
    "apart": "apartment",      
    "oaspet": "guest",
    "sef": "manager",
    "firma": "company",
    "companie": "company",
    "boala": "disease",
    "tip": "type",
    


}
                
#  Schema loading 

def load_schemas(tables_json_path: str) -> dict[str, str]:
    with open(tables_json_path, encoding="utf-8") as f:
        tables = json.load(f)

    schemas = {}
    for db in tables:
        db_id       = db["db_id"]
        table_names = db["table_names_original"]
        col_names   = db["column_names_original"]
        raw_pks = db.get("primary_keys", [])
        primary_keys = set()
        for pk in raw_pks:
            if isinstance(pk, list):
                primary_keys.update(pk) 
            else:
                primary_keys.add(pk)     
        foreign_keys = {fk[0]: fk[1] for fk in db.get("foreign_keys", [])}

        col_map = {i: col for i, (_, col) in enumerate(col_names)}

        parts = []
        for i, table in enumerate(table_names):
            table_cols = [
                (idx, col)
                for idx, (tbl_idx, col) in enumerate(col_names)
                if tbl_idx == i and col != "*"
            ]

            pk_cols  = []
            fk_cols  = []
            reg_cols = []

            for idx, col in table_cols:
                if idx in primary_keys:
                    pk_cols.append(col)
                elif idx in foreign_keys:
                    ref_col = col_map.get(foreign_keys[idx], col)
                    fk_cols.append(f"{col}→{ref_col}")
                else:
                    reg_cols.append(col)

            part = f"[TABLE] {table}"
            if pk_cols:
                part += f" [PK] {' '.join(pk_cols)}"
            if fk_cols:
                part += f" [FK] {' '.join(fk_cols)}"
            if reg_cols:
                part += f" [COL] {' '.join(reg_cols)}"

            parts.append(part)

        schemas[db_id] = " | ".join(parts)

    print(f"  Loaded schemas for {len(schemas)} databases")
    return schemas


#  Data loading 

def load_spider_ro(json_path: str, schemas: dict, schemas_raw: dict = None, 
                   use_schema_linking: bool = False, threshold: float = 0.5) -> list[dict]:
    
    path = Path(json_path)
    assert path.exists(), f"File not found: {json_path}"

    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    records = []
    skipped = 0

    for i, entry in enumerate(data):
        if i % 500 == 0:
            print(f"  Processing {i}/{len(data)}...")

        question_ro = entry.get("question_ro", "").strip()
        question_en = entry.get("question", "").strip()
        query       = entry.get("query", "").strip()
        db_id       = entry.get("db_id", "").strip()

        if not question_ro or not query:
            skipped += 1
            continue

        # Build schema string
        if use_schema_linking and schemas_raw and db_id in schemas_raw:
             schema = schema_pruning_with_linking(question_ro, db_id, schemas_raw,
                                                 threshold=0.6,question_en=question_en)
        else:
            schema = schemas.get(db_id, "")

        if query:  
           sql_type = detect_sql_type_from_query(query)
        else:     
           sql_type = detect_sql_type(question_ro)

        input_text = f"task: {sql_type} | schema: {schema} | întrebare: {question_ro}"

        records.append({
            "question_ro": question_ro,
            "question_en": question_en,
            "query":       query,
            "db_id":       db_id,
            "input_text":  input_text,
        })

    print(f"  Loaded {len(records)} records from {path.name}"
          + (f" ({skipped} skipped)" if skipped else ""))

    return records





# ── Stats ─────────────────────────────────────────────────────────────────────

def print_stats(records: list[dict], split_name: str):
    """Prints basic statistics and a few random examples including schema."""
    q_lens     = [len(r["question_ro"].split())  for r in records]
    s_lens     = [len(r["query"].split())         for r in records]
    input_lens = [len(r["input_text"].split())    for r in records]
    db_ids     = {r["db_id"] for r in records}

    print(f"\n  [{split_name}] {len(records)} examples")
    print(f"  Avg question length  : {sum(q_lens)/len(q_lens):.1f} words (max {max(q_lens)})")
    print(f"  Avg SQL length       : {sum(s_lens)/len(s_lens):.1f} tokens (max {max(s_lens)})")
    print(f"  Avg input length     : {sum(input_lens)/len(input_lens):.1f} words (max {max(input_lens)})")
    print(f"  Unique databases     : {len(db_ids)}")

    print(f"\n  Sample examples from {split_name}:")
    for r in random.sample(records, min(3, len(records))):
        print(f"    DB    : {r['db_id']}")
        print(f"    Input : {r['input_text'][:120]}...")
        print(f"    SQL   : {r['query']}")
        print()

#SQL Normalization

def normalize_sql(sql: str) -> str:
    sql = sql.strip()
    sql = sql.rstrip(";")
    parts = re.split(r"(\"[^\"]*\"|'[^']*')", sql)
    normalized_parts = []

    for part in parts:
        if part.startswith('"') and part.endswith('"'):
            content = part[1:-1]
            normalized_parts.append(f"'{content}'")
        elif part.startswith("'") and part.endswith("'"):
            normalized_parts.append(part)
        else:
            p = part.lower()
            p = re.sub(r'\s+', ' ', p)
            p = re.sub(r'\(\s*\*\s*\)', '(*)', p)
          
            p = re.sub(r'\s*(>=|<=|!=)\s*', r' \1 ', p)
            p = re.sub(r'\s*=\s*', ' = ', p)
            p = re.sub(r'\s*>\s*', ' > ', p)
            p = re.sub(r'\s*<\s*', ' < ', p)

            p = re.sub(r'\s*,\s*', ' , ', p)
            p = re.sub(r'\s*\.\s*', '.', p)

        
            p = re.sub(r'>\s+=', '>=', p)
            p = re.sub(r'<\s+=', '<=', p)
            p = re.sub(r'!\s+=', '!=', p)

            normalized_parts.append(p)

    return ''.join(normalized_parts).strip()

# Tokenize 

def preprocess_function(examples, tokenizer, max_source_len, max_target_len):
   
    model_inputs = tokenizer(
        examples["input_text"],
        max_length=max_source_len,
        padding="max_length",
        truncation=True,
    )

    normalized_queries = [normalize_sql(q) for q in examples["query"]]

    labels = tokenizer(
        text_target=normalized_queries,    
        max_length=max_target_len,
        padding="max_length",
        truncation=True,
    )

    model_inputs["labels"] = [
        [(tok if tok != tokenizer.pad_token_id else -100) for tok in label]
        for label in labels["input_ids"]
    ]

    return model_inputs

def normalize_token(word):
    word = word.lower()

    word = (word.replace("ă","a")
                .replace("â","a")
                .replace("î","i")
                .replace("ș","s")
                .replace("ț","t"))

    if word.endswith("s") and len(word) > 4:
        word = word[:-1]
    
    if word.endswith("uri"):
        word = word[:-3]
    elif word.endswith("ii"):
        word = word[:-2]
    elif word.endswith("i"):
        word = word[:-1]
    elif word.endswith("e"):
        word = word[:-1]
    
    return word

def check_truncation(tokenized_ds, raw_ds, tokenizer, max_source_len, max_target_len):
  
    print("\nTruncation check:")
    for split in ["train", "validation"]:
        n   = len(raw_ds[split])
        tok = tokenized_ds[split]

        src_truncated = sum(
            1 for ids in tok["input_ids"]
            if tokenizer.eos_token_id not in ids
        )
        tgt_truncated = sum(
            1 for lbl in tok["labels"]
            if lbl[-1] not in (-100, tokenizer.pad_token_id)
        )

        print(f"  {split:12s}: {src_truncated}/{n} inputs truncated "
              f"({src_truncated/n*100:.1f}%)  |  "
              f"{tgt_truncated}/{n} labels truncated "
              f"({tgt_truncated/n*100:.1f}%)")

        if src_truncated / n > 0.05:
            print(f"  WARNING: over 5% of inputs truncated — "
                  f"consider increasing MAX_SOURCE_LEN (currently {max_source_len})")
        if tgt_truncated / n > 0.02:
            print(f"  WARNING: over 2% of labels truncated — "
                  f"consider increasing MAX_TARGET_LEN (currently {max_target_len})")


 
def compute_similarity(a, b):  
    a_raw = a
    b_raw = b
    a = normalize_token(a)
    b = normalize_token(b)
 
    if a == b:
        return 1.0

    if a in b or b in a:
        return 1.0
    
    if RO_EN_DICT.get(a) == b:
        return 1.0

    fuzzy = SequenceMatcher(None, a, b).ratio()
    if fuzzy > 0.8:
        return fuzzy
 
    return embedding_similarity(a_raw, b_raw)



model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

def embedding_similarity(a, b):
    emb1 = get_embedding(a)
    emb2 = get_embedding(b)
    return float(util.cos_sim(emb1, emb2))



embedding_cache = {}

def get_embedding(word):
    if word not in embedding_cache:
        embedding_cache[word] = model.encode(word, convert_to_tensor=True)
    return embedding_cache[word]




def schema_linking(question_ro, db_id, schemas_raw, threshold=0.5):
   
    if db_id not in schemas_raw:
        return ''

    db = schemas_raw[db_id]

    import re
    question_words = set(
     re.sub(r'[^\w\s]', '', w)
     for w in question_ro.lower().split()
   )
    question_words -= {''}


    table_names  = db['table_names_original']
    col_names    = db['column_names_original']
    raw_pks = db.get('primary_keys', [])
    primary_keys = set()
    for pk in raw_pks:
        if isinstance(pk, list):
            primary_keys.update(pk)
        else:
            primary_keys.add(pk)
    foreign_keys = {fk[0]: fk[1] for fk in db.get('foreign_keys', [])}
    col_map      = {i: col for i, (_, col) in enumerate(col_names)}

    table_scores = {}
    for i, table in enumerate(table_names):
        score = max(
            compute_similarity(word, table)
            for word in question_words
        )
        table_scores[i] = score

    parts = []
    for i, table in enumerate(table_names):
        table_cols = [
            (idx, col)
            for idx, (tbl_idx, col) in enumerate(col_names)
            if tbl_idx == i and col != '*'
        ]

        pk_cols  = []
        fk_cols  = []
        reg_cols = []

        for idx, col in table_cols:
            col_score = max(
                compute_similarity(word, col)
                for word in question_words
            )
            is_relevant = col_score >= threshold or table_scores[i] >= threshold
            col_str = f"{col}*" if is_relevant else col

            if idx in primary_keys:
                pk_cols.append(col_str)
            elif idx in foreign_keys:
                ref_col = col_map.get(foreign_keys[idx], col)
                fk_cols.append(f"{col}→{ref_col}")
            else:
                reg_cols.append(col_str)

        part = f"[TABLE] {table} [RELEVANT]" if table_scores[i] >= threshold else f"[TABLE] {table}"
        if pk_cols:
            part += f" [PK] {' '.join(pk_cols)}"
        if fk_cols:
            part += f" [FK] {' '.join(fk_cols)}"
        if reg_cols:
            part += f" [COL] {' '.join(reg_cols)}"

        parts.append(part)

  
    return " | ".join(parts)


def detect_sql_type(question_ro: str) -> str:
    q = question_ro.lower()

  
    if any(w in q for w in ['maxim', 'cel mai mare', 'maximum', 'maximă', 'maxime']):
        return "max"

    if any(w in q for w in ['minim', 'cel mai mic', 'minimum', 'minimă', 'minime']):
        return "min"
     
    if any(w in q for w in ['medie', 'media', 'avg', 'mediu', 'medii', 'medie']):
        return "avg"

    if any(w in q for w in ['câți', 'câte', 'numărul', 'număr', 'câte', 
                             'cel puțin', 'cel mult', 'mai mult de', 'mai puțin de']):
        return "count"

    if any(w in q for w in ['diferit', 'distinct', 'unic', 'diferiți', 'diferite', 'unici']):
        return "distinct"

    if any(w in q for w in ['din fiecare', 'grupat', 'grup', 'fiecare', 'pentru fiecare']):
        return "group"

    if any(w in q for w in ['ordonat', 'ordine', 'crescător', 'descrescător', 
                             'cele mai multe', 'cei mai mulți', 'în ce an']):
        return "order"

    return "select"



def detect_sql_type_from_query(sql: str) -> str:
    s = sql.lower()

    if "max(" in s:
        return "max"
    if "min(" in s:
        return "min"
    if "avg(" in s:
        return "avg"
    if "count(" in s:
        return "count"

    if "order by" in s:
        return "order"
    if "distinct" in s:
        return "distinct"

    if "group by" in s:
        return "group"

    return "select"



def schema_pruning_with_linking(question_ro, db_id, schemas_raw, threshold=0.6, question_en=None):
    
    if db_id not in schemas_raw:
        return ''

    db = schemas_raw[db_id]

    num_tables = len(db['table_names_original'])
    if num_tables > 20:
        adaptive_threshold = 0.65
        max_tables = 6
    elif num_tables > 15:
        adaptive_threshold = 0.6
        max_tables = 8
    elif num_tables > 10:
        adaptive_threshold = 0.55
        max_tables = 10
    else:
        adaptive_threshold = threshold
        max_tables = num_tables

    question_words = set(
     re.sub(r'[^\w\s]', '', w)
     for w in question_ro.lower().split() 
)
    question_words -= {''}
    question_words -= STOPWORDS_EN
    question_words -= STOPWORDS_RO

    table_names = db['table_names_original']
    col_names = db['column_names_original']
    raw_pks = db.get('primary_keys', [])
    primary_keys = set()
    for pk in raw_pks:
        if isinstance(pk, list):
            primary_keys.update(pk)
        else:
            primary_keys.add(pk)
    foreign_keys = {fk[0]: fk[1] for fk in db.get('foreign_keys', [])}
    col_map = {i: col for i, (_, col) in enumerate(col_names)}

    table_scores = {}
    for i, table in enumerate(table_names):
        score = max(
            compute_similarity(word, table)
            for word in question_words
        )
        table_scores[i] = score

    relevant_tables = {
        i for i, score in table_scores.items()
        if score >= adaptive_threshold
    }

    col_to_table = {
        idx: tbl_idx
        for idx, (tbl_idx, col) in enumerate(col_names)
        if col != '*'
    }
    changed = True
    while changed:
     changed = False
     for fk_col, pk_col in foreign_keys.items():
        fk_table = col_to_table.get(fk_col)
        pk_table = col_to_table.get(pk_col)
        for src, dst in [(pk_table, fk_table), (fk_table, pk_table)]:
            if src in relevant_tables and dst is not None and dst not in relevant_tables:
                relevant_tables.add(dst)
                changed = True

    parts = []
    for i, table in enumerate(table_names):
        if i not in relevant_tables:
            continue

        table_cols = [
            (idx, col)
            for idx, (tbl_idx, col) in enumerate(col_names)
            if tbl_idx == i and col != '*'
        ]

        pk_cols, fk_cols, reg_cols = [], [], []

        for idx, col in table_cols:
            col_score = max(
                compute_similarity(word, col)
                for word in question_words
            )
            is_relevant = col_score >= adaptive_threshold or table_scores[i] >= adaptive_threshold
            col_str = f"{col}*" if is_relevant else col

            if idx in primary_keys:
                pk_cols.append(col_str)
            elif idx in foreign_keys:
                ref_col = col_map.get(foreign_keys[idx], col)
                fk_cols.append(f"{col}→{ref_col}")
            else:
                reg_cols.append(col_str)

        part = f"[TABLE] {table} [RELEVANT]" if table_scores[i] >= adaptive_threshold else f"[TABLE] {table}"
        if pk_cols:
            part += f" [PK] {' '.join(pk_cols)}"
        if fk_cols:
            part += f" [FK] {' '.join(fk_cols)}"
        if reg_cols:
            part += f" [COL] {' '.join(reg_cols)}"

        parts.append(part)

    if len(parts) > max_tables:
        relevant_parts = [p for p in parts if '[RELEVANT]' in p]
        irrelevant_parts = [p for p in parts if '[RELEVANT]' not in p]
        parts = (relevant_parts + irrelevant_parts)[:max_tables]

    if not parts:
        return schema_linking(question_ro, db_id, schemas_raw, threshold)


    return " | ".join(parts)

