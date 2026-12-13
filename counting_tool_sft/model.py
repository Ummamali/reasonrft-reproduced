"""Matched model and image settings for training and evaluation."""

import torch
from transformers import AutoProcessor, BitsAndBytesConfig, Qwen2VLForConditionalGeneration

from reason_rft.config import model_name

MODEL_ID = model_name("2B", "RFT", "VC")
REVISION = "3692dd13cbe82fed1f604fad2dc332b8061abccb"
MAX_PIXELS = 512 * 28 * 28


def load(rank):
    torch.cuda.set_device(rank)
    quantization = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16,
        llm_int8_skip_modules=["visual", "lm_head"],
    )
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        MODEL_ID, revision=REVISION, device_map={"": rank}, torch_dtype=torch.float16,
        quantization_config=quantization, attn_implementation="sdpa",
    )
    if not getattr(model, "is_loaded_in_4bit", False):
        raise RuntimeError("Expected the checkpoint to load in 4-bit.")
    processor = AutoProcessor.from_pretrained(
        MODEL_ID, revision=REVISION, use_fast=False, max_pixels=MAX_PIXELS,
    )
    processor.tokenizer.padding_side = "left"
    return model, processor


def chat(processor, prompt):
    user = [{"type": "image"}, {"type": "text", "text": prompt}]
    return processor.apply_chat_template(
        [{"role": "user", "content": user}], tokenize=False, add_generation_prompt=True,
    )
