To generate a separate recipe set, save the raw output from the prompt below as a local JSONL file and pass its path to the data builder described in the [Kaggle setup](README.md#run-on-kaggle). Remove any Markdown fences before combining batches.

```text
Generate 80 unique, original question recipes for a synthetic visual vehicle-counting training set.
Return exactly one JSON object per line, using only {"question":"..."}. Output raw JSONL only.
Do not supply any images, answers, explanations, programs, scene IDs, or other keys. Do not look up
or reproduce benchmark questions. Generic grammar examples are provided below.

Use precisely this grammar, with one space after each period and no newline inside a question:
  [zero, one, or two operation sentences] How many DESCRIPTION are left?
  For zero operations you may also use: How many DESCRIPTION exist?
Allowed operation sentences:
  Add N SIZE CATEGORY.
  Subtract N SIZE CATEGORY.
  Subtract all DESCRIPTION.
N is 1, 2, or 3. SIZE is small or large. CATEGORY is one of airplanes, bikes, buses, cars, motorcycles.
A DESCRIPTION is a category, objects, a size plus a category, or a size plus objects.
Use exact capitalization, plural nouns, and punctuation. Never say "remove", "bicycles", "vehicles",
"remain", or "are there".

Use this distribution:
  16 plain counts with zero operations.
  16 one-step additions or numeric subtractions. For a numeric subtraction the final description
     must include every object that can match the removed description.
  20 one-step Subtract all questions. In most, the removal intersects the target but does not remove
     the whole target: for example remove buses and ask for large objects, or remove small objects
     and ask for cars.
  16 questions with two Subtract all operations. Use distinct, intersecting descriptions for most,
     such as a size and a vehicle category, with a broader final description.
  12 mixed questions: Add N SIZE CATEGORY followed by Subtract all DESCRIPTION. The final question
     may count all objects, a size, or a category. Vary whether the added objects survive the removal.
Do not use any other two-step form. Avoid problems whose answer is identically zero because the
final filter is entirely removed, unless a later addition replaces it. Vary the category, size,
target filter, and magnitude without introducing attributes outside the grammar.

Illustrative format only:
{"question":"How many small airplanes exist?"}
{"question":"Subtract 1 large bikes. How many objects are left?"}
{"question":"Subtract all cars. How many large objects are left?"}
{"question":"Subtract all large objects. Subtract all airplanes. How many objects are left?"}
{"question":"Add 2 small motorcycles. Subtract all large objects. How many objects are left?"}
Use original combinations and output only the JSONL.
```
