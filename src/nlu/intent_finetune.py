"""Fine-tune DistilBERT for query-intent classification (runs on Colab GPU or on the laptop CPU).

What fine-tuning means here: distilbert-base-uncased is a 6-layer Transformer ENCODER (66M
parameters) pretrained on English text. We put a small classification layer on top of the vector
of its first token ([CLS]) and train ALL weights for a few epochs on our labelled queries, so the
pretrained knowledge of language ("how much", "what was ... reported") is adapted to our 6 labels.

Why an encoder-only model: classification needs one vector per query that has read the whole
query in both directions; generation (a decoder) is not needed. DistilBERT keeps ~97% of BERT's
quality with 40% fewer parameters, so it is fast enough for every query on a CPU.

Training loop (written out instead of the Trainer class, so every step is visible):
  for each epoch: shuffle, batches of 16 -> forward -> cross-entropy loss -> backward ->
  AdamW step -> learning-rate schedule step; then macro-F1 on the VALIDATION split.
  The weights of the best validation epoch are saved. Test sets are not touched here.

Run:  python -m src.nlu.intent_finetune [--variant scope_rule]   (CPU: ~6 minutes; Colab GPU: < 1 minute)
Output: models/intent_distilbert/ or models/intent_distilbert_scope_rule/ (model, tokenizer, labels.json, training_log.json)
"""
from __future__ import annotations

import argparse
import copy
import json
import random
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

from src.nlu.intent_eval import CLASSIFIER_LABELS, load_split
from src.utils.config import PROJECT_ROOT, load_config
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
cfg = load_config()
N = cfg["nlu"]
F = N["finetune"]


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def batches(texts: list[str], labels: list[int], tokenizer, batch_size: int, shuffle: bool, rng: random.Random):
    order = list(range(len(texts)))
    if shuffle:
        rng.shuffle(order)
    for start in range(0, len(order), batch_size):
        idx = order[start:start + batch_size]
        enc = tokenizer([texts[i] for i in idx], padding=True, truncation=True,
                        max_length=F["max_length"], return_tensors="pt")
        enc["labels"] = torch.tensor([labels[i] for i in idx])
        yield enc


@torch.no_grad()
def predict(model, tokenizer, texts: list[str], device: str) -> list[int]:
    model.eval()
    predicted = []
    for start in range(0, len(texts), F["batch_size"]):
        enc = tokenizer(texts[start:start + F["batch_size"]], padding=True, truncation=True,
                        max_length=F["max_length"], return_tensors="pt").to(device)
        predicted += model(**enc).logits.argmax(dim=-1).tolist()
    return predicted


def main() -> None:
    parser = argparse.ArgumentParser(description="Fine-tune the intent classifier")
    parser.add_argument("--epochs", type=int, default=F["epochs"], help="override for a quick smoke test")
    parser.add_argument("--variant", choices=list(CLASSIFIER_LABELS), default="six_labels",
                        help="scope_rule = train without the label the scope rule decides")
    parser.add_argument("--output-dir", default=None, help="relative to the project root (default from config)")
    args = parser.parse_args()
    output_dir = args.output_dir or (F["output_dir"] if args.variant == "six_labels" else F["output_dir_scope_rule"])
    labels = CLASSIFIER_LABELS[args.variant]
    seed = cfg["project"]["seed"]
    set_seed(seed)
    rng = random.Random(seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    label_to_id = {label: i for i, label in enumerate(labels)}

    train, val = load_split("train", labels), load_split("val", labels)
    x_train, y_train = train.text.tolist(), [label_to_id[l] for l in train.label]
    x_val, y_val = val.text.tolist(), [label_to_id[l] for l in val.label]

    tokenizer = AutoTokenizer.from_pretrained(N["intent_model_base"])
    model = AutoModelForSequenceClassification.from_pretrained(
        N["intent_model_base"], num_labels=len(labels),
        id2label=dict(enumerate(labels)), label2id=label_to_id).to(device)

    steps = args.epochs * -(-len(x_train) // F["batch_size"])          # ceil division
    optimizer = torch.optim.AdamW(model.parameters(), lr=F["learning_rate"], weight_decay=F["weight_decay"])
    scheduler = get_linear_schedule_with_warmup(optimizer, int(F["warmup_ratio"] * steps), steps)

    history, best_f1, best_state, start = [], -1.0, None, time.perf_counter()
    for epoch in range(1, args.epochs + 1):
        model.train()
        losses = []
        for batch in batches(x_train, y_train, tokenizer, F["batch_size"], True, rng):
            loss = model(**batch.to(device)).loss                   # cross-entropy over the labels
            loss.backward()
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()
            losses.append(loss.item())
        val_f1 = f1_score(y_val, predict(model, tokenizer, x_val, device), average="macro")
        history.append({"epoch": epoch, "train_loss": round(float(np.mean(losses)), 4),
                        "val_macro_f1": round(float(val_f1), 4),
                        "seconds": round(time.perf_counter() - start, 1)})
        log.info("epoch %d: %s", epoch, history[-1])
        if val_f1 > best_f1:                                         # keep the best epoch's weights
            best_f1, best_state = val_f1, copy.deepcopy(model.state_dict())

    model.load_state_dict(best_state)
    out = PROJECT_ROOT / output_dir
    out.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out)
    tokenizer.save_pretrained(out)
    (out / "labels.json").write_text(json.dumps(labels), encoding="utf-8")
    (out / "training_log.json").write_text(json.dumps({
        "base_model": N["intent_model_base"], "variant": args.variant, "labels": labels, "device": device,
        "gpu": torch.cuda.get_device_name(0) if device == "cuda" else None,
        "torch": torch.__version__, "n_train": len(x_train), "n_val": len(x_val),
        "best_epoch": max(history, key=lambda h: h["val_macro_f1"])["epoch"], "best_val_macro_f1": round(best_f1, 4),
        "history": history, "settings": {**F, "epochs": args.epochs}, "seed": seed, "config_hash": cfg.hash}, indent=2), encoding="utf-8")
    log.info("saved to %s (best validation macro-F1 %.3f)", out, best_f1)


if __name__ == "__main__":
    main()
