"""Generate the fixed mix of 80 question recipes for the SFT pilot."""

from itertools import product
import random

from counting.program import GRAMMARS


def default_recipes():
    rng = random.Random(31)
    categories = tuple(noun for category, noun in GRAMMARS["VC-DS"]["nouns"].items() if category is not None)
    sizes = ("small", "large")
    attributes = list(product(sizes, categories))
    plain = [f"How many {category} exist?" for category in (*categories, "objects")]
    plain += [f"How many {size} {category} are left?" for size, category in attributes]

    additions, subtractions = [], []
    for size, category in attributes:
        targets = (category, "objects", f"{size} objects")
        additions.append(f"Add {rng.randint(1, 3)} {size} {category}. How many {rng.choice(targets)} are left?")
        subtractions.append(
            f"Subtract {rng.randint(1, 2)} {size} {category}. How many {rng.choice(targets)} are left?"
        )
    numeric = rng.sample(additions, 8) + rng.sample(subtractions, 8)

    single_removal = [f"Subtract all {category}. How many {size} objects are left?" for size, category in attributes]
    single_removal += [f"Subtract all {size} objects. How many {category} are left?" for size, category in attributes]
    vehicle_first = [f"Subtract all {category}. Subtract all {size} objects. How many objects are left?"
                     for size, category in attributes]
    size_first = [f"Subtract all {size} objects. Subtract all {category}. How many objects are left?"
                  for size, category in attributes]
    double_removal = rng.sample(vehicle_first, 8) + rng.sample(size_first, 8)

    size_removal, vehicle_removal = [], []
    for index, (size, category) in enumerate(attributes):
        other_size = sizes[1 - sizes.index(size)]
        other_category = categories[(categories.index(category) + 1) % len(categories)]
        affected_size = size if index % 2 else other_size
        amount = 1 + index % 3
        size_removal.append(
            f"Add {amount} {size} {category}. Subtract all {affected_size} objects. How many {category} are left?"
        )
        vehicle_removal.append(
            f"Add {amount} {size} {category}. Subtract all {other_category}. How many {size} objects are left?"
        )
    mixed = rng.sample(size_removal, 6) + rng.sample(vehicle_removal, 6)
    questions = plain + numeric + single_removal + double_removal + mixed
    rng.shuffle(questions)
    return questions
