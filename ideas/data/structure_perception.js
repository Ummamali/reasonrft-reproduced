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
  "experiments": [
   [
    "2B ID, 820 q",
    48.8,
    49.0,
    "paper",
    "",
    "",
    null
   ],
   [
    "2B DS, 800 q",
    35.6,
    33.1,
    "paper",
    "",
    "",
    null
   ],
   [
    "7B ID, 820 q",
    58.8,
    59.3,
    "paper",
    "",
    "",
    null
   ],
   [
    "7B DS, 800 q",
    49.4,
    49.3,
    "paper",
    "",
    "",
    null
   ]
  ],
  "final": "Reference point. Reproduced within 0.5 points of the paper except 2B DS (+2.5). No improvement ideas have been tried on this task.",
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
  "final": "Not run yet.",
  "code": [
   "transcribe.ipynb",
   "transcribe/"
  ],
  "results": []
 }
];
