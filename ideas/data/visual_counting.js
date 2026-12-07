const PAGE = { title:"Visual Counting", runs:4, data:"data/visual_counting.js" };

// shown when the task tree's root is clicked; real test questions with their correct answers
PAGE.about = {
 "line": "Given an image and a question that adds or removes objects, say how many objects are left.",
 "examples": [
  {
   "title": "Add objects",
   "images": [
    {
     "src": "assets/examples/superCLEVR_new_025611.png",
     "label": "Image"
    }
   ],
   "question": "Add 2 small buses. How many objects are left?",
   "answer": "8"
  },
  {
   "title": "Remove objects",
   "images": [
    {
     "src": "assets/examples/superCLEVR_new_015967.png",
     "label": "Image"
    }
   ],
   "question": "Subtract all buses. How many objects are left?",
   "answer": "5"
  },
  {
   "title": "Two steps",
   "images": [
    {
     "src": "assets/examples/superCLEVR_new_000289.png",
     "label": "Image"
    }
   ],
   "question": "Subtract all large objects. Add 6 large buses. How many objects are left?",
   "answer": "8"
  }
 ]
};

// the task's test sets, drawn as a tree: [split, dataset, size, note]
PAGE.about.sets = [
 [
  "In-domain (ID)",
  "CLEVR-Math",
  "1,000 questions",
  "The only set with plain cubes, spheres and cylinders, the same kind of data the model was trained on."
 ],
 [
  "Domain shift (DS)",
  "Super-CLEVR",
  "1,000 questions",
  "Unlike ID, the objects are cars, buses, bikes and airplanes, which the model did not see in training."
 ]
];

// one test question from each set, in the same order as PAGE.about.sets
PAGE.about.setExamples = [
 {
  "images": [
   {
    "src": "assets/examples/CLEVR_test_049309.png",
    "label": "Image"
   }
  ],
  "question": "Subtract all cyan spheres. How many spheres are left?",
  "answer": "3"
 },
 {
  "images": [
   {
    "src": "assets/examples/superCLEVR_new_008072.png",
    "label": "Image"
   }
  ],
  "question": "Subtract all cars. Subtract all small objects. How many objects are left?",
  "answer": "3"
 }
];

// scores per test set (same order as PAGE.about.sets); row: [model, authors, reproduced, our best, method]
PAGE.about.achieved = [
 {"rows": [["2B", 96.8, 96.5, 97.0, "Multi-view voting"], ["7B", 95.6, 95.2, null, ""]], "note": ""},
 {"rows": [["2B DS-D", 60.0, 58.5, 69.7, "Counting + program"], ["2B DS-M", 28.4, 28.8, 62.8, "Counting + program"], ["7B DS-D", 56.1, 57.9, 69.6, "Counting + program"], ["7B DS-M", 35.6, 32.0, 66.8, "Counting + program"]], "note": "DS-D and DS-M are the paper's two scores for this set; DS-M is the two-step questions."}
];

// question types under each test set (same order as PAGE.about.sets)
PAGE.about.groups = [
 [
  {
   "name": "Addition",
   "size": "250 questions",
   "note": "Objects are only added.",
   "example": {
    "images": [
     {
      "src": "assets/examples/CLEVR_test_050924.png",
      "label": "Image"
     }
    ],
    "question": "Add 2 brown things. How many objects exist?",
    "answer": "8"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      96.8,
      97.6,
      "Multi-view voting"
     ],
     [
      "7B",
      null,
      99.2,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Subtraction",
   "size": "250 questions",
   "note": "Objects are only removed, in one step.",
   "example": {
    "images": [
     {
      "src": "assets/examples/CLEVR_test_064311.png",
      "label": "Image"
     }
    ],
    "question": "Subtract all balls. How many objects are left?",
    "answer": "6"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      99.2,
      99.6,
      "Multi-view voting"
     ],
     [
      "7B",
      null,
      98.0,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Two subtractions",
   "size": "250 questions",
   "note": "Two removals in a row, so the second works on what the first left.",
   "example": {
    "images": [
     {
      "src": "assets/examples/CLEVR_test_010304.png",
      "label": "Image"
     }
    ],
    "question": "Subtract all balls. Subtract all red objects. How many objects are left?",
    "answer": "6"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      93.2,
      92.4,
      "Multi-view voting"
     ],
     [
      "7B",
      null,
      88.0,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Adversarial",
   "size": "250 questions",
   "note": "Asks about only one kind of object after the removals, so a removal may not affect the count.",
   "example": {
    "images": [
     {
      "src": "assets/examples/CLEVR_test_040802.png",
      "label": "Image"
     }
    ],
    "question": "Subtract all red blocks. How many yellow spheres are left?",
    "answer": "1"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      96.8,
      98.4,
      "Multi-view voting"
     ],
     [
      "7B",
      null,
      95.6,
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
   "name": "Addition",
   "size": "250 questions",
   "note": "Objects are only added.",
   "example": {
    "images": [
     {
      "src": "assets/examples/superCLEVR_new_020224.png",
      "label": "Image"
     }
    ],
    "question": "Add 7 small cars. How many cars are left?",
    "answer": "9"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      65.2,
      null,
      ""
     ],
     [
      "7B",
      null,
      65.6,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Subtraction",
   "size": "250 questions",
   "note": "Objects are only removed, in one step.",
   "example": {
    "images": [
     {
      "src": "assets/examples/superCLEVR_new_025345.png",
      "label": "Image"
     }
    ],
    "question": "Subtract 4 bikes. How many bikes are left?",
    "answer": "0"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      68.0,
      null,
      ""
     ],
     [
      "7B",
      null,
      61.2,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Two subtractions",
   "size": "250 questions",
   "note": "Two removals in a row, so the second works on what the first left.",
   "example": {
    "images": [
     {
      "src": "assets/examples/superCLEVR_new_009746.png",
      "label": "Image"
     }
    ],
    "question": "Subtract all cars. Subtract all large objects. How many objects are left?",
    "answer": "2"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      42.4,
      null,
      ""
     ],
     [
      "7B",
      null,
      46.8,
      null,
      ""
     ]
    ],
    "note": "The paper's headline tables give no score per question type."
   }
  },
  {
   "name": "Add and subtract",
   "size": "250 questions",
   "note": "A removal followed by an addition; the paper's DS-M score.",
   "example": {
    "images": [
     {
      "src": "assets/examples/superCLEVR_new_007043.png",
      "label": "Image"
     }
    ],
    "question": "Subtract all cars. Add 1 small bikes. How many objects are left?",
    "answer": "4"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      28.4,
      28.8,
      62.8,
      "Counting + program"
     ],
     [
      "7B",
      35.6,
      32.0,
      66.8,
      "Counting + program"
     ]
    ],
    "note": "The authors' scores here are the paper's DS-M numbers."
   }
  }
 ]
];

// verdict: pro (Promising) | neu (Neutral) | unp (Unpromising) | base (the reference run, not an idea).
//  Unpromising = current empirical results are negative on the benchmark.
//  Neutral     = there is a chance, but it needs more exploration.
//  Promising   = iterate on it and see whether an advanced version does better.
const IDEAS = [
  { id:"base", tested:4000, stage:"Full run", scope:"All 4 Visual Counting runs (2B and 7B, DS and ID), 1000 questions each.", title:"Reproduction", verdict:"base", parents:[], date:"2026-11",
    summary:"Run the released Reason-RFT checkpoints, one answer per question. This is the reference every idea is compared with.",
    experiments:[["VC-2B-RFT DS, 1000 q", 51.2, null, "", "", "", null], ["…2-step questions (DS-M)", 28.8, null, "", "", "", null], ["Headline numbers within 2 pts of paper", "44/48", null, "", "", "", null]],
    final:"Reference point. The weakness on 2-step out-of-domain questions is what the ideas below try to fix.", code:["reason_rft.ipynb", "reason_rft/"], results:["reason_rft_out/preds/VC-*.jsonl", "reason_rft_out/results.js"] },
  { id:"vote", tested:1000, stage:"Full run", scope:"All 1000 questions of VC-2B-RFT DS. The 7B and ID runs were not tried.", title:"Multi-view voting", verdict:"neu", parents:["base"], edge:"sample more", edgeWhy:"The single answer is weak on 2-step questions, so the first idea was to sample several answers and let them vote.", date:"2026-12",
    summary:"Ask the same question several times at temperature 0.7 and take the majority answer.",
    experiments:[["2B DS, 1000 q: majority of 5", 54.3, 51.2, "single answer", "", "", null], ["2B DS, 800 test q: majority of 5", "—", null, "single answer", "", "0.055", "+2.75"]],
    final:"Small, borderline gain. It only reuses the model's own answers, so it cannot fix a wrong step the model makes every time. Useful as a base for other ideas.", code:["improvement.ipynb", "improvement/"], results:["improvement/improvement_out/"] },
  { id:"verifier", tested:2000, stage:"Full run", scope:"All 1000 questions each of VC-2B-RFT DS and VC-2B-RFT-ID (2026-12-06); 7B was ruled out.", title:"Hidden-state verifier", verdict:"neu", parents:["vote"], edge:"weight the vote", edgeWhy:"A plain majority vote treats all answers equally. A probe on hidden states might tell which answers to trust.", date:"2026-12",
    summary:"A small probe on the hidden state at the answer token scores each answer, and the score weights the vote.",
    experiments:[["2B DS, 1000 q: verifier-weighted vote", 56.3, 54.3, "majority vote", "", "0.029", null], ["2B DS, 800 test q", "—", null, "majority vote", "", "0.052", null], ["Linear probe instead of MLP", "≈ MLP", null, "", "", "", null], ["2B ID, 1000 q: verifier-weighted vote", 96.8, 97.0, "majority vote", "+2 −4", "0.69", null]],
    final:"A real but small gain (+2.0). No gain in-domain (96.8 vs 97.0), where only 58 of 1000 questions have both right and wrong answers. It reweights existing answers, so its ceiling is low. Worth more exploration only with a different signal.", code:["verifier.ipynb", "verifier/"], results:["verifier/verifier_out/report.json", "verifier/verifier_out/ceiling.json", "verifier/verifier_out/features/", "verifier/verifier_out/VC-2B-RFT-ID/"] },
  { id:"combine", tested:1000, stage:"Full run", scope:"All 1000 questions of VC-2B-RFT DS, on the same saved features as the verifier.", title:"Combined scorer", verdict:"unp", parents:["verifier"], edge:"add more signals", edgeWhy:"Follow-up to the verifier: would adding answer probability and agreement among the answers improve on hidden states alone?", date:"2026-12",
    summary:"One linear scorer on hidden states plus answer probability plus agreement among the answers.",
    experiments:[["2B DS, 1000 q: combined scorer", "—", null, "hidden states alone", "+0 −5", "0.0625", "0"]],
    final:"No improvement over the simpler verifier, so adding these signals is not worth it.", code:["verifier.ipynb", "verifier/combine.py"], results:["verifier/verifier_out/combine.json", "verifier/verifier_out/combine.csv"] },
  { id:"inventory", tested:8, stage:"Cheap test", scope:"Smoke test only: 8 questions, to check the answer format. It failed, so the pilot (200) and full run never started.", title:"Object inventory", verdict:"unp", parents:["verifier"], edge:"voting only reweights", edgeWhy:"Voting and the verifier only reweight the model's own answers. Saved replies showed the model usually sees the objects but loses points in the steps, so we tried getting the full object list and letting a program do the steps.", date:"2026-12",
    summary:"Ask the model for a full list of objects with their attributes, then let a program answer the question from the list.",
    experiments:[["Smoke test, 8 q: usable object lists", "5/8, 3/8", null, "6/8 needed", "", "", null]],
    final:"Negative so far: the model does not follow this format. Replaced by asking only plain counts (next idea).", code:["inventory.ipynb", "inventory/"], results:[] },
  { id:"counting", best:true, tested:1000, stage:"Full run", scope:"VC-2B-RFT DS: pilot on 200 questions, then all 1000 (800 held-out test questions).", title:"Counting + program", verdict:"pro", parents:["inventory"], edge:"plain counts only", edgeWhy:"The inventory failed on format. Asking only plain counts (the question type the model was trained on) keeps the program-does-the-steps idea without the format problem.", date:"2026-12-05",
    summary:"The model answers only plain counts (\"How many large buses are there?\", the question type it was trained on). A program combines them by inclusion-exclusion. A fixed decomposition, not agentic tool use.",
    experiments:[["2B DS, 800 test q: vote of 10", 67.6, 53.5, "majority vote", "+150 −37", "<0.0001", null], ["…verifier on the same 800", 55.5, 53.5, "majority vote", "", "", null], ["2B DS, 1000 q: vote of 10", 68.0, 51.2, "single answer", "", "", null], ["…2-step questions, test", 62.5, 32.0, "single answer", "", "", null]],
    final:"Large, significant gain, the best result so far. Next step: improve the counts themselves (the off-by-one errors).", code:["counting.ipynb", "counting/"], results:["counting/counting_out/report_pilot.json", "counting/counting_out/report_test.json", "counting/counting_out/choice.json", "counting/counting_out/VC-2B-RFT-DS/"] },
  { id:"ext", tested:2000, stage:"Full run", scope:"VC-2B-RFT-ID and VC-7B-RFT-DS, 1000 questions each. VC-7B-RFT-ID (1000) is still to run.", title:"Counting on other runs", verdict:"pro", parents:["counting"], edge:"carry over", edgeWhy:"The counting method was fixed in advance, so it was run unchanged on the other Visual Counting runs to see whether it carries over.", date:"2026-12-06",
    summary:"Apply the same fixed method (vote of 10, no pilot) to the other Visual Counting runs.",
    experiments:[["7B DS, 1000 q: vote of 10", 68.9, 54.1, "majority vote", "+191 −43", "<0.0001", null], ["…best variant (count voted over 5)", 70.9, 54.1, "majority vote", "", "", null], ["2B ID, 1000 q: vote of 10", 96.4, 97.0, "majority vote", "+14 −20", "0.39", null], ["7B ID, 1000 q", "not run", null, "", "", "", null]],
    final:"Helps where the model fails at the steps (out-of-domain 2-step questions) and carries over to 7B. Does not help in-domain, where the baseline is already ~96%.", code:["counting.ipynb", "counting/"], results:["counting/counting_out/report_VC-2B-RFT-ID_all.json", "counting/counting_out/report_VC-7B-RFT-DS_all.json", "counting/counting_out/VC-2B-RFT-ID/", "counting/counting_out/VC-7B-RFT-DS/"] }
];
