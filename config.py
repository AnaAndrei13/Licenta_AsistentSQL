import torch
MODEL_PATH = "/content/drive/MyDrive/SQLModel/model_final/checkpoint-1317"
TOKENIZER_NAME = "google/mt5-xl"
TABLES_JSON = "/content/drive/MyDrive/SQLModel/data/tables.json" 
DB_PATH = None
HISTORY_FILE = "sql_chat_history.csv"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
