"""Theorem cards: short textbook facts put in front of the question, chosen by a fixed program from the question text.

Written once from a standard school geometry syllabus (not from test questions) and frozen before the pilot
(2026-12-07). A card is chosen when its pattern matches the question text (without the answer options). At most
MAX_CARDS per question, in the order of the list (specific cards first, the general circle and triangle cards last). Questions
that name no figure ("Find x.") get no card and keep the plain prompt.
"""
import re

MAX_CARDS = 3

PREFIX = "Geometry facts that may help (use only those that fit this diagram):\n{Cards}\n\n"

# (name, pattern on the lower-case question text, card)
CARDS = [
    ("tangent", r"tangent",
     "A tangent to a circle is perpendicular to the radius at the point where it touches the circle. Two tangent "
     "segments drawn from the same outside point are equal."),
    ("inscribed", r"inscribed|circumscribed",
     "An inscribed angle is half of the arc it cuts off. An angle inscribed in a semicircle is 90 degrees. Opposite "
     "angles of a quadrilateral inscribed in a circle add up to 180 degrees."),
    ("chord", r"chord",
     "A radius perpendicular to a chord cuts the chord in half. Equal chords cut off equal arcs. For two chords that "
     "cross inside a circle, the two pieces of one multiply to the same number as the two pieces of the other."),
    ("secant", r"secant",
     "For two secants from one outside point: (outside part) x (whole secant) is the same for both; for a tangent "
     "from that point it equals the tangent squared. The angle between them is half the difference of the two arcs."),
    ("arc", r"\barcs?\b|widehat|sector|central angle",
     "A central angle has the same measure as its arc; a whole circle is 360 degrees. Arc length = (angle / 360) x "
     "2 x pi x r. Sector area = (angle / 360) x pi x r^2."),
    ("polygon", r"polygon|pentagon|hexagon|heptagon|octagon|nonagon|decagon|regular",
     "The interior angles of a polygon with n sides add up to (n - 2) x 180 degrees, and its exterior angles add up to "
     "360. Each interior angle of a regular polygon is (n - 2) x 180 / n."),
    ("right", r"right triangle|right angle|hypotenuse|\bsin\b|\bcos\b|\btan\b|trigonometr|altitude",
     "In a right triangle a^2 + b^2 = c^2, where c is the hypotenuse. sin = opposite / hypotenuse, cos = adjacent / "
     "hypotenuse, tan = opposite / adjacent. A 30-60-90 triangle has sides x, x*sqrt(3), 2x; a 45-45-90 triangle has "
     "sides x, x, x*sqrt(2)."),
    ("isosceles", r"isosceles|equilateral",
     "In an isosceles triangle the two base angles are equal, and the altitude from the top vertex cuts the base in "
     "half. Every angle of an equilateral triangle is 60 degrees."),
    ("similar", r"similar|\\sim\b|scale factor",
     "In similar figures corresponding angles are equal and corresponding sides all have the same ratio k. Perimeters "
     "have ratio k and areas have ratio k^2."),
    ("congruent", r"congruent|\\cong",
     "Congruent figures have all corresponding sides equal and all corresponding angles equal."),
    ("parallel", r"parallel(?!ogram)|transversal",
     "When a line crosses two parallel lines, corresponding angles are equal and alternate interior angles are equal; "
     "two interior angles on the same side add up to 180 degrees."),
    ("parallelogram", r"parallelogram",
     "In a parallelogram opposite sides are equal and parallel, opposite angles are equal, neighbouring angles add up "
     "to 180 degrees, and the diagonals cut each other in half. Area = base x height."),
    ("rhombus", r"rhombus",
     "A rhombus has four equal sides. Its diagonals are perpendicular, cut each other in half and bisect the angles. "
     "Area = (diagonal 1 x diagonal 2) / 2."),
    ("rectangle", r"rectangle|square [a-z]{4}\b|\ba square\b",
     "A rectangle has four 90 degree angles and equal diagonals that cut each other in half. A square is a rectangle "
     "with four equal sides; its diagonals are perpendicular."),
    ("trapezoid", r"trapezoid",
     "A trapezoid has one pair of parallel sides (the bases). Area = (base 1 + base 2) / 2 x height. Its midsegment "
     "= (base 1 + base 2) / 2. In an isosceles trapezoid the legs are equal and the base angles are equal."),
    ("kite", r"\bkite",
     "A kite has two pairs of equal neighbouring sides. Its diagonals are perpendicular, and area = (diagonal 1 x "
     "diagonal 2) / 2."),
    ("centres", r"centroid|incenter|circumcenter|orthocenter|median",
     "The centroid divides each median in the ratio 2 : 1, the longer part next to the vertex. The incenter is "
     "equally far from the three sides; the circumcenter is equally far from the three vertices."),
    ("midsegment", r"midsegment|midpoint",
     "A segment joining the midpoints of two sides of a triangle is parallel to the third side and half as long."),
    ("bisector", r"bisector|bisects",
     "An angle bisector of a triangle divides the opposite side in the same ratio as the two sides next to it. Any "
     "point on the perpendicular bisector of a segment is equally far from its two ends."),
    ("circle", r"circle|odot|radius|diameter|circumference",
     "Circumference = 2 x pi x r = pi x d. Area of a circle = pi x r^2. All radii of a circle are equal, and the "
     "diameter is twice the radius."),
    ("triangle", r"triangle",
     "The angles of a triangle add up to 180 degrees. An exterior angle equals the sum of the two interior angles not "
     "next to it. Area = base x height / 2."),
]


def question_text(problem):
    """The question itself: after 'Question:' and before 'Choices:', in lower case."""
    text = re.split(r"Choices:|Options:", problem.split("Question:", 1)[-1])[0]
    return text.lower()


def chosen(problem):
    """Names of the cards for a question, at most MAX_CARDS."""
    text = question_text(problem)
    return [name for name, pattern, _ in CARDS if re.search(pattern, text)][:MAX_CARDS]


def prefix(problem):
    """The text put in front of the prompt, or '' when no card fits."""
    names = chosen(problem)
    if not names:
        return ""
    text = {name: card for name, _, card in CARDS}
    return PREFIX.format(Cards="\n".join(f"- {text[n]}" for n in names))
