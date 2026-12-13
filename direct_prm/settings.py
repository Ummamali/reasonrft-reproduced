"""Pinned inputs and shared settings for the 2B and 7B evaluations."""
import hashlib
import json
from pathlib import Path
BASELINE_URL = "https://github.com/Ummamali/reasonrft-reproduced.git"
BASELINE_REVISION = "3f445a4251009975e95fe76c8656cd61f2192733"
MODEL = "Qwen/Qwen3-VL-4B-Instruct"
MODEL_REVISION = "ebb281ec70b05090aa6165b016eac8ec08e71b17"
DATASET = "tanhuajie2001/Reason-RFT-CoT-Dataset"
DATASET_REVISION = "cd50ce0"
TEST_FILES = {
    "ID": "test_jsons/Structure-Perception-id-test-820.json",
    "DS": "test_jsons/Structure-Perception-ood-test-800.json",
}
SIZES = {"ID": 820, "DS": 800}
MAX_NEW_TOKENS = 512
COMPACT_TOKENS = 128
MAX_BATCH_SIZE = 8
IMAGE_SIZE = {"shortest_edge": 4 * 32**2, "longest_edge": 768 * 32**2}
MIN_GAIN_PP = 3


DIRECT_PROMPT = """Solve the requested quantity using the diagram. Give a brief derivation, then end
with one <answer>...</answer> tag. For multiple choice, put only the letter A, B, C or D in the tag.
For open questions, put only the numeric or symbolic result in the tag. If you cannot determine
the requested quantity, put unknown in the tag."""
RETRY_PROMPT = """Solve the question from the diagram. Reply with just <answer>...</answer>.
Use only A, B, C or D for multiple choice, or the numeric or symbolic result for an open question.
Use <answer>unknown</answer> if you cannot determine the requested quantity."""

COMPACT_PROMPT = """Solve the problem using the diagram. Write the final answer on your FIRST line in
the form Answer: <result>. For multiple choice, <result> is a single letter A, B, C or D.
For other questions, write only the numeric or symbolic result. Use Answer: unknown if needed.
After the first line you may give one short sentence of reasoning."""

BASELINES = ("single", "vote", "prm")
CONTROLS = ("direct", "qwen_retry", "qwen_compact_retry")
METHODS = BASELINES + CONTROLS + ("vote_fallback", "prm_fallback", "pool_oracle")
ARMS = ("direct", "retry", "compact")
PILOT_MANIFEST_SHA = "f206ef522c6a308d7e3f706778dabab4fddf42420ee38c8680fe6cb76ec12952"
PILOT_RESPONSES_NAME = "responses-8ff04d96e8b3.json"
PILOT_RESPONSES_SHA = "36be162eea3d6da4164793aab84c02e24a06929aa90a02e02383352345ae2cd4"

PRIOR_DIAGRAMS = frozenset(Path(__file__).with_name("pilot_diagrams.txt").read_text(encoding="utf-8").split())
MODEL_SIZES = ("2B", "7B")
HELPER_RECIPE = {
    "model": MODEL, "model_revision": MODEL_REVISION,
    "dataset": DATASET, "dataset_revision": DATASET_REVISION, "dtype": "float16",
    "image_size": IMAGE_SIZE,
    "token_limits": {"direct": MAX_NEW_TOKENS, "retry": MAX_NEW_TOKENS, "compact": COMPACT_TOKENS},
    "prompts": {"direct": DIRECT_PROMPT, "retry": RETRY_PROMPT, "compact": COMPACT_PROMPT},
}
HELPER_RECIPE_ID = hashlib.sha256(json.dumps(HELPER_RECIPE, sort_keys=True).encode()).hexdigest()[:12]
PRM_METHOD = "PRM pick (product of step scores)"
BASELINE_FIELDS = {
    "single": "Single answer (reproduction)",
    "vote": "Majority vote (8 answers)",
    "prm": PRM_METHOD,
    "pool_oracle": "Ceiling: one of the 8 answers is right",
}
