import numpy as np
import evaluate
import re
from processing_data import normalize_sql


from transformers import (
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    MT5ForConditionalGeneration,
    Seq2SeqTrainer,
    Seq2SeqTrainingArguments,
    EarlyStoppingCallback,
)


def load_model_and_tokenizer(model_name: str, dropout_rate: float = 0.1):
    
    print(f"Loading tokenizer and model: {model_name}...")
    tokenizer = AutoTokenizer.from_pretrained(model_name, local_files_only=True if '/' in model_name and 'google' not in model_name else False)
    model = MT5ForConditionalGeneration.from_pretrained(
        model_name,
        dropout_rate=dropout_rate,
        local_files_only=True if '/' in model_name and 'google' not in model_name else False
    )
    print(f"  Model parameters: {model.num_parameters():,}")
    return model, tokenizer


def build_compute_metrics(tokenizer):
    bleu_metric = evaluate.load("sacrebleu")

    def compute_metrics(eval_preds):
        preds, labels = eval_preds

        if isinstance(preds, tuple):
            preds = preds[0]

        preds  = np.where(preds  != -100, preds,  tokenizer.pad_token_id)
        labels = np.where(labels != -100, labels, tokenizer.pad_token_id)

        decoded_preds  = tokenizer.batch_decode(preds,  skip_special_tokens=True)
        decoded_labels = tokenizer.batch_decode(labels, skip_special_tokens=True)

        decoded_preds  = [normalize_sql(p) for p in decoded_preds]
        decoded_labels = [normalize_sql(l) for l in decoded_labels]

        # BLEU
        bleu = bleu_metric.compute(
            predictions=decoded_preds,
            references=[[l] for l in decoded_labels],
        )

        # Exact Match
        exact_matches = sum(p == l for p, l in zip(decoded_preds, decoded_labels))
        exact_match_pct = exact_matches / len(decoded_preds) * 100

        # Accuracy 
        def is_accurate(pred, gold):
            def extract(sql, keyword, stop):
                pattern = rf'{keyword}(.+?)(?:{stop}|$)'
                m = re.search(pattern, sql.lower())
                return m.group(1).strip() if m else None

            correct = 0
            total   = 0
            for clause, stop in [
                ("select", "from|where|group|order|limit"),
                ("from",   "where|group|order|limit"),
                ("where",  "group|order|limit"),
            ]:
                g = extract(gold, clause, stop)
                p = extract(pred, clause, stop)
                if g:
                    total += 1
                    if p and p == g:
                        correct += 1

            return correct == total if total > 0 else False

        accuracy = sum(
            is_accurate(p, l) 
            for p, l in zip(decoded_preds, decoded_labels)
        ) / len(decoded_preds) * 100

        return {
            "bleu":        round(bleu["score"], 2),
            "exact_match": round(exact_match_pct, 2),
            "accuracy":    round(accuracy, 2),
        }

    return compute_metrics


def get_training_args(
    output_dir: str,
    epochs: int,
    batch_size: int,
    learning_rate: float,
    fp16: bool,
    grad_accum: int,
):
  
    return Seq2SeqTrainingArguments(
        output_dir=output_dir,

        
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size * 2,

        learning_rate=learning_rate,
        optim="adafactor",
        lr_scheduler_type="cosine",
        weight_decay=0.01,
        warmup_steps=250,
      
     
        predict_with_generate=True,
        generation_max_length=300,
        generation_num_beams=5,

        
        eval_strategy="epoch",
        save_strategy="epoch",
        save_total_limit=5,          
        load_best_model_at_end=True,
        metric_for_best_model="exact_match",  
        greater_is_better=True,       

        
        logging_steps=50,
        report_to="none",
        run_name="mt5-xl-spider_ro", 

       
        fp16=False,     
        bf16=fp16,
        gradient_checkpointing=True,
        gradient_accumulation_steps=grad_accum,
       
        dataloader_num_workers=4,      
        dataloader_pin_memory=True, 

        seed=42,
        push_to_hub=False,
    )


def build_trainer(
    model,
    tokenizer,
    training_args,
    train_dataset,
    val_dataset,
):
   
    data_collator = DataCollatorForSeq2Seq(
        tokenizer=tokenizer,
        model=model,
        label_pad_token_id=-100,
        pad_to_multiple_of=8 if training_args.fp16 else None,
    )

    return Seq2SeqTrainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        processing_class=tokenizer,
        data_collator=data_collator,
        compute_metrics=build_compute_metrics(tokenizer),
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3)],
    )