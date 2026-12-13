"""Launch through torchrun with one quantized replica on each GPU."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from PIL import Image
from torch.utils.data import Dataset
from transformers import Trainer, TrainerCallback, TrainingArguments, set_seed

from .model import REVISION, chat, load
from .protocol import tagged, tool_prompt


class Traces(Dataset):
    def __init__(self, data, arm):
        self.data = data
        self.arm = arm
        self.rows = [json.loads(line) for line in (data / "train.jsonl").read_text().splitlines()]

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        target = row["target"] if self.arm == "policy" else tagged(row["answer"])
        with Image.open(self.data / row["image"]) as image:
            return tool_prompt(row["question"]), target, image.convert("RGB")


class TimeLimit(TrainerCallback):
    def __init__(self, deadline):
        self.deadline = deadline

    def on_step_end(self, args, state, control, **kwargs):
        stop = torch.tensor(int(time.time() >= self.deadline), device=args.device)
        torch.distributed.all_reduce(stop, op=torch.distributed.ReduceOp.MAX)
        if stop.item():
            control.should_save = True
            control.should_training_stop = True
        return control


def last_complete_checkpoint(output):
    required = ("trainer_state.json", "optimizer.pt", "scheduler.pt", "scaler.pt",
                "rng_state_0.pth", "rng_state_1.pth", "adapter_model.safetensors")
    complete = [path for path in output.glob("checkpoint-*")
                if path.name.rsplit("-", 1)[-1].isdigit() and all((path / file).is_file() for file in required)]
    return str(max(complete, key=lambda path: int(path.name.rsplit("-", 1)[-1]))) if complete else None


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--data", type=Path, required=True)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--arm", choices=["policy", "answer_only"], required=True)
    cli.add_argument("--max-steps", type=int, default=192)
    cli.add_argument("--hours", type=float, default=2.5)
    cli.add_argument("--seed", type=int, default=31)
    args = cli.parse_args()
    if args.max_steps <= 0 or args.hours <= 0:
        cli.error("--max-steps and --hours must be positive")
    rank = int(os.environ["LOCAL_RANK"])
    if int(os.environ["WORLD_SIZE"]) != 2 or torch.cuda.device_count() != 2:
        raise RuntimeError("Use torchrun with two visible T4 GPUs and --nproc-per-node=2.")
    torch.cuda.set_device(rank)
    torch.distributed.init_process_group("nccl")
    deadline = time.time() + args.hours * 3600
    tr_args = TrainingArguments(
        output_dir=str(args.output), max_steps=args.max_steps, seed=args.seed, data_seed=args.seed,
        per_device_train_batch_size=1, gradient_accumulation_steps=4, fp16=True,
        learning_rate=1e-4, warmup_ratio=0.05, max_grad_norm=1.0, optim="adamw_torch",
        save_steps=24, save_total_limit=2, logging_steps=8, report_to="none",
        remove_unused_columns=False, ddp_find_unused_parameters=False, dataloader_num_workers=0,
        gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False},
    )
    manifest = {"arm": args.arm, "steps": args.max_steps, "seed": args.seed, "model_revision": REVISION,
                "data": hashlib.sha256((args.data / "train.jsonl").read_bytes()).hexdigest()}
    manifest_file = args.output / "training_config.json"
    if tr_args.process_index == 0:
        args.output.mkdir(parents=True, exist_ok=True)
        if manifest_file.exists() and json.loads(manifest_file.read_text()) != manifest:
            raise ValueError(f"Training configuration changed. Choose a new output folder: {args.output}")
        manifest_file.write_text(json.dumps(manifest, indent=2))
    torch.distributed.barrier()
    final = args.output / "adapter"
    if (final / "adapter_model.safetensors").exists() and (final / "complete.json").exists():
        if json.loads((final / "complete.json").read_text())["steps"] >= args.max_steps:
            return
    set_seed(args.seed)
    model, processor = load(rank)
    model.config.use_cache = False
    model = prepare_model_for_kbit_training(
        model, gradient_checkpointing_kwargs={"use_reentrant": False},
    )
    # Qwen2-VL's vision tower uses qkv/proj, while language attention uses q_proj/v_proj.
    model = get_peft_model(model, LoraConfig(
        r=16, lora_alpha=32, lora_dropout=0.0, target_modules=["q_proj", "v_proj"],
        task_type="CAUSAL_LM",
    ))
    if any(p.requires_grad and "visual" in name for name, p in model.named_parameters()):
        raise RuntimeError("The vision tower must be frozen.")
    if rank == 0:
        model.print_trainable_parameters()

    def collate(examples):
        (prompt, target, image), = examples
        inputs = processor(text=[chat(processor, prompt)], images=[image], return_tensors="pt")
        prefix = inputs["input_ids"]
        opening, body = target.split(">", 1)
        ids = processor.tokenizer.encode(opening + ">", add_special_tokens=False)
        ids.extend(processor.tokenizer.encode(body, add_special_tokens=False))
        ids.append(processor.tokenizer.convert_tokens_to_ids("<|im_end|>"))
        suffix = torch.tensor([ids], dtype=prefix.dtype)
        inputs["input_ids"] = torch.cat((prefix, suffix), dim=1)
        inputs["attention_mask"] = torch.ones_like(inputs["input_ids"])
        inputs["labels"] = torch.cat((torch.full_like(prefix, -100), suffix), dim=1)
        return inputs

    trainer = Trainer(
        model=model, args=tr_args, train_dataset=Traces(args.data, args.arm),
        data_collator=collate, callbacks=[TimeLimit(deadline)],
    )
    checkpoint = last_complete_checkpoint(args.output)
    trainer.train(resume_from_checkpoint=checkpoint)
    trainer.save_model(str(final))
    if trainer.is_world_process_zero():
        (final / "complete.json").write_text(json.dumps({"steps": trainer.state.global_step}))


if __name__ == "__main__":
    main()
