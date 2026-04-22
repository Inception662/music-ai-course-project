from __future__ import annotations

import argparse
import json

import numpy as np
from laion_clap import CLAP_Module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--labels-json", required=True)
    args = parser.parse_args()

    labels = json.loads(args.labels_json)

    model = CLAP_Module(enable_fusion=False, device="cpu")
    model.load_ckpt()

    audio_emb = model.get_audio_embedding_from_filelist([args.audio], use_tensor=False)[0]
    text_embs = model.get_text_embedding(labels, use_tensor=False)

    audio_norm = _normalize(audio_emb)
    text_norm = _normalize(text_embs)
    scores = text_norm @ audio_norm

    ranked = [
        {"label": label, "score": round(float(score), 4)}
        for label, score in sorted(zip(labels, scores), key=lambda item: item[1], reverse=True)
    ]

    print(
        json.dumps(
            {
                "top_label": ranked[0]["label"] if ranked else "unknown",
                "scores": ranked,
            },
            ensure_ascii=False,
        )
    )


def _normalize(x: np.ndarray) -> np.ndarray:
    if x.ndim == 1:
        denom = np.linalg.norm(x)
        return x / denom if denom > 0 else x
    denom = np.linalg.norm(x, axis=1, keepdims=True)
    denom[denom == 0] = 1.0
    return x / denom


if __name__ == "__main__":
    main()
