"""Interactive / CLI inference script for Model 1 (TF-IDF + Logistic Regression)."""

from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np

DEFAULT_MODEL_PATH = Path("models/model1/model1_tfidf_logreg.joblib")


def predict_text(model, text: str, top_k: int = 3) -> None:
    probs = model.predict_proba([text])[0]
    classes = model.classes_
    order = np.argsort(-probs)
    top_cat = classes[order[0]]
    top_conf = float(probs[order[0]])

    print(f"\nInput     : {text}")
    print(f"Predicted : {top_cat} ({top_conf * 100:.2f}% confidence)")
    print("Top scores:")
    for idx in order[:top_k]:
        print(f"  - {classes[idx]:15s}: {probs[idx] * 100:.2f}%")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test Model 1 with custom input.")
    parser.add_argument(
        "text",
        nargs="*",
        help="Optional service request text. Omit to enter interactive mode.",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Path to trained joblib pipeline.",
    )
    args = parser.parse_args()

    model = joblib.load(args.model)

    if args.text:
        predict_text(model, " ".join(args.text))
        return

    print(f"Loaded Model 1 from {args.model}")
    print("Type a service request and press Enter (type 'exit' or 'quit' to stop).")
    while True:
        try:
            user_input = input("\nRequest> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input or user_input.lower() in {"exit", "quit"}:
            break
        predict_text(model, user_input)


if __name__ == "__main__":
    main()

