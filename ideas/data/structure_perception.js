const PAGE = { title:"Structure Perception", runs:4, total:3240, size:"4 runs, 3,240 questions", data:"data/structure_perception.js" };

// shown when the task tree's root is clicked; real test questions with their correct answers
PAGE.about = {
 "line": "Given a diagram or image and a question about it, mostly geometry, give the answer: a number or a choice letter.",
 "examples": [
  {
   "title": "Angle in a diagram",
   "images": [
    {
     "src": "assets/examples/6050.png",
     "label": "Image"
    }
   ],
   "question": "What is the measure of angle B if angle D in the parallelogram ABCD is 60 degrees?",
   "answer": "60"
  },
  {
   "title": "Reading a diagram",
   "images": [
    {
     "src": "assets/examples/1583.png",
     "label": "Image"
    }
   ],
   "question": "How many points are located on the circumference of the circle in the given diagram?",
   "answer": "3"
  },
  {
   "title": "Multiple choice (out-of-domain set)",
   "images": [
    {
     "src": "assets/examples/test-Geometry3K-2c629faf-8a73-412e-9536-66d29cb1ddf2.jpg",
     "label": "Image"
    }
   ],
   "question": "Hint: Please answer the question and provide the correct option letter, e.g., A, B, C, D, at the end.\nQuestion: In parallelogram ABCD, what is the length of CD?\nChoices:\n(A) 6\n(B) 9\n(C) 12\n(D) 18",
   "answer": "A"
  }
 ]
};

// the task's test sets, drawn as a tree: [split, dataset, size, note]
PAGE.about.sets = [
 [
  "In-domain (ID)",
  "GeoMath",
  "820 questions",
  "The only set that mixes geometry with questions about everyday images, and matches the training data."
 ],
 [
  "Domain shift (DS)",
  "Geometry3K",
  "800 questions",
  "Unlike ID, it is textbook geometry from a different source (Geometry3K), not seen in training."
 ]
];

// one test question from each set, in the same order as PAGE.about.sets
PAGE.about.setExamples = [
 {
  "images": [
   {
    "src": "assets/examples/1914.png",
    "label": "Image"
   }
  ],
  "question": "If AB is 9.0, what is the perimeter of the square HGIJ?",
  "answer": "36.0"
 },
 {
  "images": [
   {
    "src": "assets/examples/test-Geometry3K-c41c8ae7-3dc6-405e-b187-98bd9a221f6f.jpg",
    "label": "Image"
   }
  ],
  "question": "Hint: Please answer the question and provide the correct option letter, e.g., A, B, C, D, at the end.\nQuestion: Determine the value of z.\nChoices:\n(A) 12\n(B) 13\n(C) 14\n(D) 15",
  "answer": "C"
 }
];

// scores per test set (same order as PAGE.about.sets); row: [model, authors, reproduced, our best, method]
PAGE.about.achieved = [
 {"rows": [["2B", 49.0, 48.8, null, ""], ["7B", 59.3, 58.8, null, ""]], "note": "No improvement ideas have been tried yet."},
 {"rows": [["2B", 33.1, 35.6, null, ""], ["7B", 49.3, 49.4, null, ""]], "note": "No improvement ideas have been tried yet."}
];

// question types under each test set (same order as PAGE.about.sets)
PAGE.about.groups = [
 [
  {
   "name": "Multiple choice",
   "size": "298 questions",
   "note": "The answer is one of the letters A to D.",
   "example": {
    "images": [
     {
      "src": "assets/examples/7492.png",
      "label": "Image"
     }
    ],
    "question": "Given that AB measures 12.0, what is the perimeter of the quadrilateral ECGH?\nChoices:\nA: 62.5\nB: 31.5\nC: 55.5\nD: 48.0",
    "answer": "D"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      61.07,
      null,
      ""
     ],
     [
      "7B",
      null,
      79.19,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Free answer",
   "size": "522 questions",
   "note": "No options are given, so the model has to produce the value itself.",
   "example": {
    "images": [
     {
      "src": "assets/examples/1914.png",
      "label": "Image"
     }
    ],
    "question": "If AB is 9.0, what is the perimeter of the square HGIJ?",
    "answer": "36.0"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      41.76,
      null,
      ""
     ],
     [
      "7B",
      null,
      47.13,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  }
 ],
 [
  {
   "name": "Multiple choice",
   "size": "400 questions",
   "note": "The answer is one of the letters A to D.",
   "example": {
    "images": [
     {
      "src": "assets/examples/test-Geometry3K-07ab0477-3037-41f6-8dbf-7ce0d0101079.jpg",
      "label": "Image"
     }
    ],
    "question": "Hint: Please answer the question and provide the correct option letter, e.g., A, B, C, D, at the end.\nQuestion: Find m \\angle M.\nChoices:\n(A) 62\n(B) 71\n(C) 96\n(D) 106",
    "answer": "C"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      40.75,
      null,
      ""
     ],
     [
      "7B",
      null,
      56.75,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Free answer",
   "size": "400 questions",
   "note": "No options are given, so the model has to produce the value itself.",
   "example": {
    "images": [
     {
      "src": "assets/examples/test-Geometry3K-7c419a64-8b90-4186-9295-3be9d2699e46.jpg",
      "label": "Image"
     }
    ],
    "question": "Hint: Please answer the question and provide the final answer at the end.\nQuestion: Find the measure of angle 4",
    "answer": "127"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      30.5,
      null,
      ""
     ],
     [
      "7B",
      null,
      42.0,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  }
 ]
];

// verdict: pro (Promising) | neu (Neutral) | unp (Unpromising) | idea (Untested) | base (the reference run, not an idea).
const IDEAS = [
 {
  "id": "base",
  "tested": 3240,
  "stage": "Full run",
  "scope": "All 4 Structure Perception runs of Reason-RFT: 2B and 7B, ID (820 questions) and DS (800 questions).",
  "title": "Reproduction",
  "verdict": "base",
  "parents": [],
  "date": "2026-11",
  "summary": "Run the released Reason-RFT checkpoints, one answer per question. This is the reference any idea would be compared with.",
  "experiments": [],
  "final": "Reference point. Reproduced within 0.5 points of the paper except 2B DS (+2.5). Analysis of the saved replies (2026-12-07): the main weakness is 2B on DS (Geometry3K, 35.5; free answer 30.2, multiple choice 40.8, angle questions 34.3 on 300). The training adds little there (base model 32.6). The model loses points reading the diagram and choosing the relation, not in the calculation: arithmetic slips are in about 11% of wrong replies, and on 'find x' questions only 2 of 103 wrong answers come from solving a correct equation wrongly. Typical errors: an angle's label taken as its value, angles called equal when they add up to 180, an invented radius. On multiple choice, 40% of 2B replies end on a number that is not an option. Answers are unstable: 2B RFT or 2B base is right on 48.9% of DS. The ID 'how many' photo questions (235, 2B 40, 7B 43) look weak too, but many of their correct answers are vague, so they are not a target.",
  "code": [
   "reason_rft.ipynb",
   "reason_rft/"
  ],
  "results": [
   "reason_rft_out/preds/SP-*.jsonl",
   "reason_rft_out/results.js"
  ]
 },
 {
  "id": "transcribe",
  "tested": 0,
  "stage": "Not run",
  "scope": "Code ready, not run yet: pilot on SP-2B-RFT DS (Geometry3K), every 4th question (200). The choose half (100) picks the way of combining, the score half (100) scores it once. The other 600 are not run without asking.",
  "title": "Transcribe, then solve",
  "verdict": "idea",
  "parents": [
   "base"
  ],
  "edge": "misreads the diagram",
  "edgeWhy": "On Geometry3K the 2B model gets the calculation right but sets up the wrong equation from the diagram (labels taken as values, wrong angle relations). Handing the steps to a program, as in the counting method, cannot fix that, so the reading step is made explicit instead. The two 2B runs disagree a lot (either right on 48.9% vs 35.5), so several answers also have room to help.",
  "date": "2026-12-07",
  "summary": "Two steps. First the base Qwen2-VL-2B (Reason-RFT itself solved instead of listing in the smoke test) lists everything written or marked in the diagram: point names, given lengths and angles, expressions such as (3y - 11)°, which numbers are angle names rather than values, and marked relations (parallel, perpendicular, equal sides, tangent). Then Reason-RFT solves the question using that list. Per question: 5 plain answers at T=0.7; one transcription and answer at T=0.1; 5 transcriptions and answers at T=0.7. Four ways of combining (transcribe then solve at T=0.1; vote of 5; vote of 5 where a multiple-choice reply whose reasoning ends on no option counts half; vote of 10 with the plain answers); the choose half picks one. Go-on rule, fixed in advance: it scores higher than both the single answer and the plain vote of 5 on the score half (sign test reported).",
  "experiments": [],
  "final": "Not run. Analysis of the saved replies (2026-12-07) suggests little room: questions whose text already states the numbers score only 37.3 (2B) vs 33.6 for diagram-only questions, so a perfect list of the numbers would add little. Superseded by Theorem cards.",
  "code": [
   "transcribe.ipynb",
   "transcribe/"
  ],
  "results": []
 },
 {
  "id": "cards",
  "tested": 0,
  "stage": "Code ready",
  "scope": "Pilot on SP-2B-RFT DS (Geometry3K): every 4th question (200), of which 106 get a card. Code ready, not run yet; same Kaggle session as the PRM pick (assist.ipynb). The other 600 are not run without asking.",
  "title": "Theorem cards",
  "verdict": "idea",
  "parents": [
   "base"
  ],
  "edge": "picks the wrong theorem",
  "edgeWhy": "Offline checks on the saved replies (2026-12-07) rule out the cheap fixes. Not calculation or answer form (3 free answers are right but scored wrong). Not image size (the smallest images score highest; training images are similar). Not the choice between standard angle relations (trying equal / 90 / 180 / 360 on the model's own expressions hits the right option on 49 of 117 'find x' questions, the same as the model). Not voting (RFT + Zero-RL + base 2B vote: 36.5 vs 35.1). Not facts in the text (37.3 vs 33.6), and not perfect diagram facts (Structure facts diagnostic: 32.2 vs 39.7). What is left is knowledge: the 2B model trails the 7B by 16 points on questions that name a figure type (32.9 vs 49.2; polygons 27.8 vs 58.3), and wrong replies use the wrong rule (a regular pentagon's angle as 120, similar figures' areas in the wrong ratio).",
  "date": "2026-12-07",
  "summary": "Before the question, Reason-RFT gets 1 to 3 short textbook facts (cards) chosen by a fixed program from the question text alone (keywords: tangent, inscribed, chord, secant, arc, polygon, right triangle and trig, isosceles, similar, congruent, parallel lines, parallelogram, rhombus, rectangle and square, trapezoid, kite, triangle centres, midsegment, bisector, circle, triangle; 21 cards, specific ones first). The deck is written once from a standard geometry syllabus, not from test questions, and frozen before the pilot. No marks card: diagram facts hurt in the diagnostic. Nothing is trained, no extra model. One answer with cards at T=0.1 against the plain answer of the same session (T=0.1); questions without a card keep the plain answer. Go-on rule, fixed in advance: cards minus plain >= 3 points on all 200 (sign test reported; the 106 questions with a card reported separately). Risk: like the diagram facts, extra text may distract the 2B model.",
  "experiments": [],
  "final": "Not run yet. Data notes from the analysis: the authors' Geometry3K-train-3794-cot.json contains all 800 test questions with solutions (2847 of 3794 items reuse a test image), so it must never be used for retrieval; the model's own training file is clean apart from 64 test items whose image also appears in training (scores there 35.9 vs 35.1, no inflation); only 214 of the 800 test items come from the official Geometry3K test split.",
  "code": [
   "assist.ipynb",
   "assist/cards.py"
  ],
  "results": [
   "assist/assist_out/"
  ]
 },
 {
  "id": "prm",
  "tested": 0,
  "stage": "Code ready",
  "scope": "Pilot on SP-2B-RFT DS (Geometry3K): every 4th question (200). The choose half (i%8==0, 100) picks how the PRM scores are used, the score half (i%8==4, 100) scores it once. Code ready, not run yet; same Kaggle session as Theorem cards (assist.ipynb). The other 600 are not run without asking.",
  "title": "PRM pick (process reward model)",
  "verdict": "idea",
  "parents": [
   "base"
  ],
  "edge": "its own steps go wrong",
  "edgeWhy": "The 2B model's errors are in the reasoning steps (wrong rule, wrong relation), and it cannot be told the right knowledge in the prompt without being distracted. A separately trained checker can instead judge its steps after the fact and pick the answer whose reasoning holds up. Unlike a vote, the judge is outside the model, and it looks at the steps, not only the final answers.",
  "date": "2026-12-07",
  "summary": "Reason-RFT writes 8 answers at T=0.7. Qwen-VL-PRM-3B (arXiv 2509.23250; Qwen2.5-VL-3B trained on VL-PRM300K from RAVEN, AI2D, DVQA, VQAv2, CLEVR-Math and InfoVQA, so no Geometry3K) sees the image, the question and the answer split into steps (sentences merged into at most 8, then the final answer), and gives every step the probability that the solution is still correct (its authors' prompt and '+'/'-' reading). Candidates (choose half picks one): keep the answer with the highest lowest-step, mean, last-step or product score; or a vote weighted by the lowest-step score. Go-on rule, fixed in advance: higher than both the majority vote of the same 8 answers and the single answer on the score half (sign tests reported). Also reported: how well the PRM separates right from wrong answers of the same question (AUC).",
  "experiments": [],
  "final": "Not run yet.",
  "code": [
   "assist.ipynb",
   "assist/prm.py"
  ],
  "results": [
   "assist/assist_out/"
  ]
 },
 {
  "id": "facts",
  "tested": 0,
  "stage": "Done",
  "scope": "Diagnostic on SP-2B-RFT DS: the 214 questions whose diagram is in the official Geometry3K test split (108 diagrams), three passes at T=0.1.",
  "title": "Structure facts from a parser (diagnostic)",
  "verdict": "unp",
  "parents": [
   "transcribe"
  ],
  "edge": "needs a better reader",
  "edgeWhy": "Transcribe used the base 2B model as the reader, which reads the structure badly. In the failed replies we read, Reason-RFT has the numbers but misses the structure (parallel arrows, bisector marks, the right-angle mark, which sides correspond). A dedicated diagram parser (PGDPNet) could supply it. First test whether the model can use correct structure facts at all, before setting the parser up.",
  "date": "2026-12-07",
  "summary": "Inter-GPS publishes, for the Geometry3K test diagrams, hand-annotated logic forms and the output of its own automatic parser (not trained on them). A converter turns them into short sentences (lengths, angles, angle names, perpendicular, parallel, equal marks, points on segments, rough point positions). Reason-RFT answers with the authors' prompt three times: plain; with annotated facts (ceiling, not a method); with parser facts. Rule fixed in advance: annotated minus plain >= 10 points: build the PGDPNet step (scored only on the 183 questions PGDPNet did not train on); < 5: stop; in between: decide with the user. Data note: PGDPNet's training set (PGDP5K) contains 617 of the 800 test diagrams.",
  "experiments": [
   ["Annotated facts (ceiling), 214 q", 32.2, 39.7, "plain answer", "+21 / −37", "0.048", null],
   ["Inter-GPS parser facts, 214 q", 30.8, 39.7, "plain answer", "+21 / −40", "0.020", null]
  ],
  "final": "Negative (Kaggle, 2026-12-07, about 15 min on T4 x2). Plain answer 39.7 (reproduction 39.3 on the same 214). Hand-annotated facts 32.2 (-7.5; +21 -37, p 0.048); Inter-GPS parser facts 30.8 (+21 -40, p 0.020); annotated vs parser +32 -29. Replies stay readable (205/214 vs 203). Rule fixed in advance: stop. Even perfect structure facts make Reason-RFT 2B worse, so no diagram parser (PGDPNet) can help it this way. The per-question files were lost (the Kaggle session restarted before the download); the numbers above were read from the notebook output.",
  "code": [
   "facts.ipynb",
   "facts/"
  ],
  "results": []
 }
];
