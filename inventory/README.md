# Inventory, then a program

An inference-time improvement for Reason-RFT on Visual Counting (VC-2B-RFT-DS). The frozen model is asked only to
list the objects in the image; a short program answers the question from that list. Nothing is trained.

So far: single answer 51.2, majority vote of 5 answers 54.3, hidden-state verifier 56.3 (all 1000 questions).

**Status: stopped after the smoke test.** Both question versions failed on format (usable lists 5 and 3 of 8, then
4 and 3 of 8): the model leaves sizes out or writes "medium", and copied the example line. The analysis below still
holds; `../counting/` follows it up by asking only for counts.

## 1. What could be changed

**Parts of the model and of answering a question**

| Part | What it does | What we know about it |
|---|---|---|
| Image size | Qwen2-VL resizes each image; 14-pixel patches, 2x2 merged into one token | Enlarged views (1.5x, 2x) scored *lower* alone (49.5, 48.0 against 53.0, pilot). Not the bottleneck |
| Vision encoder (ViT, about 0.6B) | Turns the image into tokens | Most wrong counts are too low (68 against 25, pilot): objects are missed. Shared by every view and sample |
| Projector (merger) | Maps vision tokens into the language model | Not separable from the encoder without training |
| Language model (Qwen2-1.5B) | Lists objects, reasons, answers | See section 2: loses most points on 2-step questions |
| Prompt | The authors' prompt: the question, then "thinking in `<think>`, answer in `<answer>`" | Fixed by the authors; asks for no object list |
| Decoding | Temperature, top-p, 768 new tokens | T=0.7 x 5 with a vote: +3.1. T=0.1 x 5: no gain. 42 of 6000 replies never finish |
| Answer reading | The text in `<answer>` is the answer | The answer often differs from the reasoning just before it |
| Choosing among answers | Majority vote; verifier-weighted vote | Verifier +2.0 over the vote. Probability and agreement add nothing (follow-up 1) |

**Training steps of Reason-RFT** (none of them can be rerun here cheaply: all need GPU training of a 2B model)

| Step | What could be changed |
|---|---|
| Base model (Qwen2-VL-2B-Instruct) | A stronger vision encoder or higher image resolution during training |
| Stage 1, SFT on chain-of-thought data | Make the chain of thought list every object in a fixed form before reasoning |
| Stage 2, GRPO with a format reward and an accuracy reward | A reward for an answer that agrees with the model's own list; more samples per question |
| Training data (CLEVR-Math; VC-DS is the out-of-domain Super-CLEVR) | Super-CLEVR images, or data for the type -> category mapping (scooter is a motorcycle) |

## 2. What the saved replies show

Every VC-DS question uses size (large, small) and one of 5 categories (airplane, bike, bus, car, motorcycle), with
at most 2 add or subtract steps (125 templates). So the answer is fixed once the number of objects of each size and
category is known. The rest is bookkeeping.

**Single-answer accuracy by question type** (all 1000):

| addition | subtraction | add-sub (2 steps) | subtract twice (2 steps) |
|---|---|---|---|
| 65.2 | 68.4 | 28.8 | 42.4 |

Add-sub needs the same counting as addition and subtraction. If perception were the only problem, about
0.65 x 0.68 = 44% would be expected, not 29%.

**The program on the model's own list.** `program.py` reads the first numbered list in a reply's thinking and
answers the question from it. On the 825 saved replies whose list is complete-looking (each item has a size and a
vehicle type), compared with the same replies' own answers:

| Question type | Replies | Model's answer | Program on its list | Fixed / broken |
|---|---|---|---|---|
| addition | 150 | 42.0 | 42.7 | 11 / 10 |
| subtraction | 173 | 48.6 | 39.9 | 17 / 32 |
| add-sub | 298 | 22.1 | **54.4** | 125 / 29 |
| subtract twice | 204 | 48.5 | **57.4** | 51 / 33 |
| all | 825 | 37.8 | **49.9** | 204 / 104 |

Wrong answers seen in these replies: a list of 7 objects followed by "a total of 8"; a scooter counted as a bike;
reasoning that ends at 3 objects followed by `<answer>2</answer>`. These replies are a selected group: only about 1 reply
in 7 has such a list, and replies to a question often list only the objects it asks about.

**Bottleneck.** On 2-step questions the model loses most of its points after it has seen the objects, in the
steps. The verifier only chooses among answers that already went through those steps, so it cannot fix them. On
1-step questions the limit is perception, and the program does not help there.

## 3. The method

1. **Inventory.** The same model, image, image size and sampling as the saved replies. Only the question changes, to
   the text in `settings.py` (INVENTORY_QUESTION): count the objects and list each as `number. size color type`, with
   the 21 Super-CLEVR types named. It is put into the authors' own prompt, so the trained `<think>/<answer>` format
   stays. 6 lists per image: one at T=0.1, five at T=0.7.
   Question version 2. Version 1 failed the smoke test on format alone (5 and 3 of 8 lists could be used): the
   model often wrote "medium" as a size or left the size out. Version 2 shows one example line (`1. large red
   sedan`) and says the size is only large or small. Only the format was looked at, not whether answers were right.
   The report counts lists that start with the example line, in case the model copies it.
2. **Program** (`program.py`). Each type is mapped to its Super-CLEVR category (Li et al., CVPR 2023). Lines that
   name no vehicle are dropped (the scenes hold only vehicles). The question's steps are carried out on the list.
3. **Combining.** Four ways, fixed in `settings.py` (CANDIDATES) before any list was made:
   - vote of the 5 program answers;
   - program vote on 2-step questions, the saved majority vote on 1-step questions (motivated by the table above);
   - one median list (per size and category, the median count of the 5 lists), then the program;
   - vote of 10: the 5 program answers and the 5 saved answers.

   If no list of a question can be read, the saved majority vote is used.

## 4. Decided before running it

- **Pilot:** the same 200 questions as `improvement/` (every 5th). The way of combining with the best overall pilot
  score becomes the final method (ties go to the one listed first), saved in `choice.json`. Nothing else is chosen.
- **Test:** the other 800 questions, run once. **Main comparison:** the final method against the majority vote of the
  5 saved answers, overall score, two-sided sign test, p below 0.05.
- Also reported: all 1000 questions, every way of combining, one list at T=0.1, the program on the saved replies' own
  lists (exploratory), and checks on the lists (how many can be read, dropped lines, does the stated total match the
  list, program answer minus truth).
- **Stop after the smoke test** if fewer than 6 of the 8 lists per pass can be read. The smoke report stops the
  notebook by itself, so an unattended run stops too.
- For comparison, the verifier scored 55.5 on the test 800 and 56.3 on all 1000. Its choices per question were not
  saved, so there is no sign test against it.

## Files

| File | What it does |
|---|---|
| `../inventory.ipynb` | The notebook for Kaggle or Colab |
| `settings.py` | The question, the passes, the object types, the splits, the ways of combining. Read this first |
| `program.py` | Reads a list from a reply and answers a question from it. No GPU, no model |
| `generate.py` | Asks the model for the lists, one worker per GPU |
| `report.py` | Combines, scores with the authors' function, compares. No GPU |
| `run.py` | Entry point for the notebook |

Output: `inventory_out/` with the lists (`VC-2B-RFT-DS/inv*.jsonl`), `choice.json`, `report_*.json` and `report_*.csv`.
