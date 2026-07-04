import sys
sys.path.append('/content/drive/MyDrive/SQLModel/src')

import json
import os
import sqlite3
from pathlib import Path

import streamlit as st
import torch
from transformers import AutoTokenizer, MT5ForConditionalGeneration, BitsAndBytesConfig

from config import MODEL_PATH, TOKENIZER_NAME, TABLES_JSON, DB_PATH, DEVICE
from processing_data import (
    load_schemas as _load_schemas_flat,
    schema_pruning_with_linking,
    detect_sql_type,
)


@st.cache_resource
def load_model():
    is_local_tokenizer = os.path.isdir(TOKENIZER_NAME)
    tokenizer = AutoTokenizer.from_pretrained(
        TOKENIZER_NAME, local_files_only=is_local_tokenizer
    )

    is_local_path = os.path.isdir(MODEL_PATH)

    if DEVICE == "cuda":
        model = MT5ForConditionalGeneration.from_pretrained(
            MODEL_PATH,
            local_files_only=is_local_path,
            torch_dtype=torch.float16,
            low_cpu_mem_usage=True,
        )
        model.to(DEVICE)
    else:
        quantization_config = BitsAndBytesConfig(load_in_8bit=True)
        model = MT5ForConditionalGeneration.from_pretrained(
            MODEL_PATH,
            local_files_only=is_local_path,
            quantization_config=quantization_config,
            device_map="cpu",
        )
    model.eval()
    return model, tokenizer


@st.cache_resource
def load_schemas():
    if not Path(TABLES_JSON).exists():
        return {}, {}

    schemas = _load_schemas_flat(TABLES_JSON)

    with open(TABLES_JSON, encoding="utf-8") as f:
        tables_raw_list = json.load(f)
    schemas_raw = {db["db_id"]: db for db in tables_raw_list}

    return schemas, schemas_raw


def _execute_sql(sql, db_id, db_path):
    db_file = os.path.join(db_path, db_id, f"{db_id}.sqlite")
    if not os.path.exists(db_file):
        return None
    try:
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        cursor.execute(sql)
        result = cursor.fetchall()
        conn.close()
        return set(map(tuple, result))
    except Exception:
        return None


def generate_sql(
    question,
    model,
    tokenizer,
    schemas_raw=None,
    db_id=None,
    schema_text=None,
    n_beams=8,
):
    if schemas_raw and db_id and db_id in schemas_raw:
        schema = schema_pruning_with_linking(question, db_id, schemas_raw)
    else:
        schema = schema_text or ""

    sql_type = detect_sql_type(question)
    input_text = f"task: {sql_type} | schema: {schema} | întrebare: {question}"

    inputs = tokenizer(
        input_text, return_tensors="pt", max_length=768, truncation=True
    )
    inputs = {k: v.to(DEVICE) for k, v in inputs.items()}

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=300,
            num_beams=n_beams,
            num_return_sequences=n_beams,
            early_stopping=True,
        )

    candidates = [
        tokenizer.decode(o, skip_special_tokens=True).strip() for o in outputs
    ]
    top1 = candidates[0]

    if DB_PATH and db_id and os.path.isdir(DB_PATH):
        for sql in candidates:
            if _execute_sql(sql, db_id, DB_PATH) is not None:
                return sql

    return top1