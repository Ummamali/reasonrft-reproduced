"""Load a model and generate answers.

Both classes work the same way: create one with a model folder, then call generate(questions).
generate returns one (text, reason it stopped) pair per question.
"""
import io

from .config import MAX_NEW_TOKENS, TEMPERATURE, TOP_K, TOP_P


def open_images(question):
    from PIL import Image
    images = []
    for source in question["images"]:
        if isinstance(source, bytes):  # general benchmarks
            image = Image.open(io.BytesIO(source)).convert("RGB")
        else:  # core image file, passed as stored, like the authors do
            image = Image.open(source)
            image.load()
        images.append(image)
    return images


def chat_text(processor, question):
    """Wrap the question in Qwen2-VL's chat format."""
    return processor.apply_chat_template([{"role": "user", "content": question["content"]}],
                                         tokenize=False, add_generation_prompt=True)


class VLLMModel:
    """Main option: vLLM, which the authors also used. gpus=2 splits one model across two GPUs."""
    batch_size = 64

    def __init__(self, folder, dtype, gpus, limits):
        from transformers import AutoProcessor
        from vllm import LLM, SamplingParams
        self.processor = AutoProcessor.from_pretrained(folder)
        extra = {"distributed_executor_backend": "mp"} if gpus > 1 else {}
        self.llm = LLM(
            model=folder, dtype=dtype, tensor_parallel_size=gpus, gpu_memory_utilization=0.9,
            max_model_len=limits["ctx"], limit_mm_per_prompt={"image": limits["images"]},
            mm_processor_kwargs={"min_pixels": 3136, "max_pixels": limits["pixels"]},
            enable_prefix_caching=True, trust_remote_code=True, enforce_eager=True, seed=0, **extra)
        self.sampling = SamplingParams(temperature=TEMPERATURE, top_p=TOP_P, top_k=TOP_K,
                                       max_tokens=MAX_NEW_TOKENS, seed=0)

    def generate(self, questions):
        requests = []
        for q in questions:
            request = {"prompt": chat_text(self.processor, q)}
            if q["images"]:
                request["multi_modal_data"] = {"image": open_images(q)}
            requests.append(request)
        results = self.llm.generate(requests, sampling_params=self.sampling, use_tqdm=False)
        return [(r.outputs[0].text, r.outputs[0].finish_reason) for r in results]


class HFModel:
    """Slower fallback using plain Hugging Face transformers."""
    batch_size = 8

    def __init__(self, folder, dtype, gpus, limits):
        import torch
        from transformers import AutoProcessor, Qwen2VLForConditionalGeneration
        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(folder, min_pixels=3136, max_pixels=limits["pixels"],
                                                       padding_side="left")
        self.model = Qwen2VLForConditionalGeneration.from_pretrained(
            folder, torch_dtype=getattr(torch, dtype), attn_implementation="sdpa",
            device_map="auto" if torch.cuda.is_available() else None).eval()
        torch.manual_seed(0)

    def generate(self, questions):
        texts = [chat_text(self.processor, q) for q in questions]
        images = [image for q in questions for image in open_images(q)]
        inputs = self.processor(text=texts, images=images or None, padding=True,
                                return_tensors="pt").to(self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=True, temperature=TEMPERATURE,
                                      top_p=TOP_P, top_k=TOP_K, use_cache=True)
        tokenizer = self.processor.tokenizer
        end_tokens = {tokenizer.eos_token_id, tokenizer.pad_token_id}
        answers = []
        for tokens in out[:, inputs["input_ids"].shape[1]:]:  # without the question
            reason = "stop" if int(tokens[-1]) in end_tokens else "length"
            answers.append((tokenizer.decode(tokens, skip_special_tokens=True), reason))
        return answers


def load_model(backend, folder, dtype, gpus, limits):
    if backend == "vllm":
        return VLLMModel(folder, dtype, gpus, limits)
    return HFModel(folder, dtype, gpus, limits)
