from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import scipy.io.wavfile
import soundfile as sf
import torch
from scipy.signal import resample_poly
from transformers import AutoProcessor, MusicgenForConditionalGeneration


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model-name", default="facebook/musicgen-small")
    parser.add_argument("--max-new-tokens", type=int, default=400)
    parser.add_argument("--guidance-scale", type=float, default=3.0)
    parser.add_argument("--audio-prompt", default=None)
    parser.add_argument("--audio-prompt-seconds", type=float, default=8.0)
    args = parser.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    local_files_only = os.getenv("MUSICGEN_LOCAL_FILES_ONLY", "1") == "1"

    processor = AutoProcessor.from_pretrained(args.model_name, local_files_only=local_files_only)
    model = MusicgenForConditionalGeneration.from_pretrained(
        args.model_name,
        torch_dtype=dtype,
        local_files_only=local_files_only,
    ).to(device)

    if args.audio_prompt:
        audio_prompt, sampling_rate = sf.read(args.audio_prompt, always_2d=False)
        if getattr(audio_prompt, "ndim", 1) > 1:
            audio_prompt = audio_prompt.mean(axis=1)
        if sampling_rate != 32000:
            audio_prompt = resample_poly(audio_prompt, 32000, sampling_rate)
            sampling_rate = 32000
        max_prompt_samples = int(args.audio_prompt_seconds * sampling_rate)
        audio_prompt = audio_prompt[:max_prompt_samples]
        inputs = processor(
            audio=audio_prompt,
            sampling_rate=sampling_rate,
            text=[args.prompt],
            padding=True,
            return_tensors="pt",
        )
    else:
        inputs = processor(
            text=[args.prompt],
            padding=True,
            return_tensors="pt",
        )
    inputs = {key: value.to(device) for key, value in inputs.items()}

    with torch.no_grad():
        audio_values = model.generate(
            **inputs,
            do_sample=True,
            guidance_scale=args.guidance_scale,
            max_new_tokens=args.max_new_tokens,
        )

    sampling_rate = model.config.audio_encoder.sampling_rate
    audio = audio_values[0, 0].detach().cpu().numpy()
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    scipy.io.wavfile.write(str(output_path), rate=sampling_rate, data=audio)

    print(
        json.dumps(
            {
                "output_path": str(output_path),
                "sampling_rate": sampling_rate,
                "duration_seconds_estimate": round(len(audio) / sampling_rate, 2),
                "device": device,
                "model_name": args.model_name,
                "used_audio_prompt": bool(args.audio_prompt),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
