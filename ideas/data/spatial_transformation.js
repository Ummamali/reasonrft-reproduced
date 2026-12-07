const PAGE = { title:"Spatial Transformation", runs:6, data:"data/spatial_transformation.js" };

// shown when the task tree's root is clicked; real test questions with their correct answers
PAGE.about = {
 "line": "Given a starting scene, a final scene and the list of starting objects, name the steps that turn one into the other.",
 "examples": [
  {
   "title": "One object, two changes",
   "images": [
    {
     "src": "assets/examples/img_359000-init.C.png",
     "label": "Starting scene"
    },
    {
     "src": "assets/examples/img_359000-fin.C.png",
     "label": "Final scene"
    }
   ],
   "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, cylinder, medium, red, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
   "answer": "change_color(0, purple), change_size(0, large)"
  },
  {
   "title": "A shape change and a move",
   "images": [
    {
     "src": "assets/examples/img_353542-init.C.png",
     "label": "Starting scene"
    },
    {
     "src": "assets/examples/img_353542-fin.C.png",
     "label": "Final scene"
    }
   ],
   "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, cube, large, yellow, glass)\n(1, cylinder, large, red, rubber)\n(2, cube, medium, yellow, rubber)\n(3, cylinder, small, cyan, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
   "answer": "change_position(1, front), change_shape(2, cylinder)"
  },
  {
   "title": "A colour change and a move",
   "images": [
    {
     "src": "assets/examples/img_110051-init.C.png",
     "label": "Starting scene"
    },
    {
     "src": "assets/examples/img_110051-fin.C.png",
     "label": "Final scene"
    }
   ],
   "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, sphere, large, purple, glass)\n(1, cylinder, small, red, metal)\n(2, cylinder, small, purple, metal)\nWhat is the transformation process that can achieve the change from inital state to final state?",
   "answer": "change_color(1, purple), change_position(2, behind_left)"
  }
 ]
};

// the task's test sets, drawn as a tree: [split, dataset, size, note]
PAGE.about.sets = [
 [
  "In-domain (ID)",
  "TRANCE",
  "1,000 questions",
  "The only set where the camera does not move between the two images, as in training."
 ],
 [
  "Domain shift, left (DS-L)",
  "TRANCE",
  "1,000 questions",
  "The final scene is seen from the left, so objects seem to shift even when they did not move."
 ],
 [
  "Domain shift, right (DS-R)",
  "TRANCE",
  "1,000 questions",
  "The final scene is seen from the right, so the apparent shifts go the opposite way to DS-L."
 ]
];

// one test question from each set, in the same order as PAGE.about.sets
PAGE.about.setExamples = [
 {
  "images": [
   {
    "src": "assets/examples/img_271492-init.C.png",
    "label": "Starting scene"
   },
   {
    "src": "assets/examples/img_271492-fin.C.png",
    "label": "Final scene"
   }
  ],
  "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, cylinder, small, purple, glass)\n(1, cube, medium, blue, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
  "answer": "change_position(0, behind), change_shape(1, sphere)"
 },
 {
  "images": [
   {
    "src": "assets/examples/img_271492-init.C.png",
    "label": "Starting scene"
   },
   {
    "src": "assets/examples/img_271492-fin.L.png",
    "label": "Final scene"
   }
  ],
  "question": "The first image shows the central view of initial state, the second image shows the left view of final state, and the attributes of the initial objects are listed below:\n(0, cylinder, small, purple, glass)\n(1, cube, medium, blue, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
  "answer": "change_position(0, behind), change_shape(1, sphere)"
 },
 {
  "images": [
   {
    "src": "assets/examples/img_271492-init.C.png",
    "label": "Starting scene"
   },
   {
    "src": "assets/examples/img_271492-fin.R.png",
    "label": "Final scene"
   }
  ],
  "question": "The first image shows the central view of initial state, the second image shows the right view of final state, and the attributes of the initial objects are listed below:\n(0, cylinder, small, purple, glass)\n(1, cube, medium, blue, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
  "answer": "change_position(0, behind), change_shape(1, sphere)"
 }
];

// scores per test set (same order as PAGE.about.sets); row: [model, authors, reproduced, our best, method]
PAGE.about.achieved = [
 {"rows": [["2B", 74.6, 74.9, 87.4, "Colour-matched objects"], ["7B", 80.0, 80.1, null, ""]], "note": "Our best is on a 200-question pilot (2B only), where the single answer scores 76.1. Δ is against the 1,000-question reproduced score, so it is not a like-for-like gain."},
 {"rows": [["2B", 64.1, 64.0, 70.4, "Learned checker (add)"], ["7B", 59.4, 55.1, null, ""]], "note": "Our best is on a 200-question pilot (2B only), where the single answer scores 64.9. Δ is against the 1,000-question reproduced score, so it is not a like-for-like gain."},
 {"rows": [["2B", 64.1, 63.7, 71.5, "Learned checker (add)"], ["7B", 58.6, 55.5, null, ""]], "note": "Our best is on a 200-question pilot (2B only), where the single answer scores 61.4. Δ is against the 1,000-question reproduced score, so it is not a like-for-like gain."}
];

// question types under each test set (same order as PAGE.about.sets)
PAGE.about.groups = [
 [
  {
   "name": "1 step",
   "size": "250 questions",
   "note": "The correct answer has exactly 1 change.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_145739-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_145739-fin.C.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, red, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, yellow)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      74.78,
      86.5,
      "Colour-matched objects"
     ],
     [
      "7B",
      null,
      80.82,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 74.5. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "2 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 2 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_359000-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_359000-fin.C.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, cylinder, medium, red, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, purple), change_size(0, large)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      74.58,
      88.5,
      "Colour-matched objects"
     ],
     [
      "7B",
      null,
      79.01,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 78.7. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "3 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 3 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_379260-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_379260-fin.C.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, cube, large, gray, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_shape(0, sphere), change_position(0, behind), change_size(0, small)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      76.55,
      88.8,
      "Colour-matched objects"
     ],
     [
      "7B",
      null,
      81.52,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 75.3. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "4 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 4 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_434167-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_434167-fin.C.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, gray, rubber)\n(1, cube, medium, gray, glass)\n(2, sphere, medium, gray, glass)\n(3, sphere, small, brown, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_position(3, front_left), change_size(1, large), change_material(1, rubber), change_shape(1, sphere)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      73.61,
      85.8,
      "Colour-matched objects"
     ],
     [
      "7B",
      null,
      78.89,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 76.0. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  }
 ],
 [
  {
   "name": "1 step",
   "size": "250 questions",
   "note": "The correct answer has exactly 1 change.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_145739-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_145739-fin.L.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the left view of final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, red, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, yellow)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      53.67,
      55.2,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      36.32,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 52.2. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "2 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 2 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_359000-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_359000-fin.L.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the left view of final state, and the attributes of the initial objects are listed below:\n(0, cylinder, medium, red, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, purple), change_size(0, large)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      65.62,
      75.8,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      52.52,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 68.6. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "3 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 3 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_379260-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_379260-fin.L.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the left view of final state, and the attributes of the initial objects are listed below:\n(0, cube, large, gray, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_shape(0, sphere), change_position(0, behind), change_size(0, small)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      69.52,
      71.8,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      64.04,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 67.3. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "4 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 4 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_434167-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_434167-fin.L.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the left view of final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, gray, rubber)\n(1, cube, medium, gray, glass)\n(2, sphere, medium, gray, glass)\n(3, sphere, small, brown, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_position(3, front_left), change_size(1, large), change_material(1, rubber), change_shape(1, sphere)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      67.24,
      78.9,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      67.67,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 71.6. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  }
 ],
 [
  {
   "name": "1 step",
   "size": "250 questions",
   "note": "The correct answer has exactly 1 change.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_145739-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_145739-fin.R.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the right view of final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, red, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, yellow)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      53.53,
      55.2,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      35.44,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 47.5. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "2 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 2 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_359000-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_359000-fin.R.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the right view of final state, and the attributes of the initial objects are listed below:\n(0, cylinder, medium, red, glass)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_color(0, purple), change_size(0, large)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      66.08,
      73.9,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      54.38,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 65.4. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "3 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 3 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_379260-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_379260-fin.R.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the right view of final state, and the attributes of the initial objects are listed below:\n(0, cube, large, gray, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_shape(0, sphere), change_position(0, behind), change_size(0, small)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      68.26,
      78.5,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      62.72,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 63.2. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  },
  {
   "name": "4 steps",
   "size": "250 questions",
   "note": "The correct answer has exactly 4 changes.",
   "example": {
    "images": [
     {
      "src": "assets/examples/img_434167-init.C.png",
      "label": "Starting scene"
     },
     {
      "src": "assets/examples/img_434167-fin.R.png",
      "label": "Final scene"
     }
    ],
    "question": "The first image shows the central view of initial state, the second image shows the right view of final state, and the attributes of the initial objects are listed below:\n(0, sphere, medium, gray, rubber)\n(1, cube, medium, gray, glass)\n(2, sphere, medium, gray, glass)\n(3, sphere, small, brown, rubber)\nWhat is the transformation process that can achieve the change from inital state to final state?",
    "answer": "change_position(3, front_left), change_size(1, large), change_material(1, rubber), change_shape(1, sphere)"
   },
   "achieved": {
    "rows": [
     [
      "2B",
      null,
      66.98,
      78.4,
      "Learned checker (add)"
     ],
     [
      "7B",
      null,
      69.29,
      null,
      ""
     ]
    ],
    "note": "Our best is on the 50 pilot questions of this type (2B only), where the single answer scores 69.6. Δ is against the full-set reproduced score, so it is not a like-for-like gain."
   }
  }
 ]
];

// verdict: pro (Promising) | neu (Neutral) | unp (Unpromising) | idea (Untested) | base (the reference run, not an idea).
//  Untested    = an idea on paper only: no empirical evaluation yet.
//  Unpromising = current empirical results are negative on the benchmark.
//  Neutral     = there is a chance, but it needs more exploration.
//  Promising   = iterate on it and see whether an advanced version does better.
const IDEAS = [
  { id:"base", tested:6000, stage:"Full run", scope:"All 6 Spatial Transformation runs of Reason-RFT (2B and 7B; ID, DS-L, DS-R), 1000 questions each. The analysis below uses the saved replies; no GPU needed.", title:"Reproduction", verdict:"base", parents:[], date:"2026-11",
    summary:"Run the released Reason-RFT checkpoints, one answer per question. The model sees the starting scene, the final scene and a list of the starting objects (id, shape, size, color, material). It answers with 1 to 4 steps such as change_color(5, blue) or change_position(3, front). The authors' scorer gives partial credit per step and divides by the longer of the two step lists.",
    experiments:[["2B ID, 1000 q", 74.9, null, "", "", "", null], ["2B DS-L / DS-R, 1000 q each", "64.0 / 63.7", null, "", "", "", null], ["2B: moves found (change_position)", "1%", null, "attributes 78–94%", "", "", null], ["2B ID with perfect moves (oracle)", 91.2, 74.9, "single answer", "", "", null], ["2B DS-L with perfect moves (oracle)", 77.6, 64.0, "single answer", "", "", null], ["7B DS-L: wrong extra steps removed (oracle)", 66.2, 55.1, "single answer", "", "", null]],
    final:"Reference point. Two weaknesses: the model almost never finds the moved object (45% of questions have one move), and on the left and right views it adds attribute changes that did not happen.", code:["reason_rft.ipynb", "reason_rft/"], results:["reason_rft_out/preds/ST-*.jsonl", "reason_rft_out/results.js"] },
  { id:"locate", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, every 5th question (200) of ID, DS-L and DS-R; boxes only, combined with the saved single answer. Settings chosen on one half of the pilot, scored on the other. The 800 test questions were not used. Run on Kaggle, 2026-12-06 (about 22 min).", title:"Locate and align", verdict:"unp", parents:["base"], edge:"the model misses moves", edgeWhy:"Moves are worth up to +16 points and the model finds 1% of them. Asking it again cannot help, so the move is computed from object positions instead.", date:"2026-12-06",
    summary:"The model only draws a box around each listed object, in the starting image and in the final image (Qwen2-VL's built-in grounding). A program aligns the two images on the objects that did not move (one floor mapping per view; for ID the camera is the same), finds the object that is far from where it should be, and turns its offset into one of the 8 directions. Fixed decomposition, as in the counting method. Box finder: the Reason-RFT checkpoint, median of 3 boxes (the base Qwen2-VL-2B was dropped after the smoke test: 65% readable boxes, 7x slower).",
    experiments:[["ID, 200 q: saved steps + program move", 76.1, 76.1, "single answer", "+25 −20", "0.55", null], ["DS-L, 200 q", 63.2, 64.9, "single answer", "+20 −36", "0.044", null], ["DS-R, 200 q", 60.1, 61.4, "single answer", "+35 −52", "0.086", null], ["All 600 q", 66.5, 67.5, "single answer", "+80 −108", "0.049", null], ["…ceiling: correct move added", 80.6, 67.5, "single answer", "", "", null], ["Moved object has the largest offset", "101/255", null, "93% in simulation", "", "", null], ["Exact move added / false moves", "11/255, 96/345", null, "", "", "", null]],
    final:"Negative. The trained checkpoint still draws a readable box every time (100%, 96% of objects located in both images), but the boxes are not precise enough to see a move: the moved object stands out in only 40% of moved scenes (separation 0.73 on ID, 0.55-0.60 on the other views), and the direction is right for about half of those. The program adds more wrong moves than right ones, so the method loses points on DS-L and DS-R and breaks even on ID.", code:["locate.ipynb", "locate/"], results:["locate/locate_out/"] },
  { id:"detect", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set as Locate and align; settings chosen on one half, scored on the other. The 800 test questions were not used. Run on Kaggle, 2026-12-06 (interactive session, a few minutes).", title:"Moves from a detector", verdict:"neu", parents:["locate"], edge:"boxes too imprecise", edgeWhy:"Reason-RFT's boxes hit the wrong object about 30% of the time, so a dedicated object detector finds the objects instead.", date:"2026-12-06",
    summary:"Grounding DINO (tiny) boxes every cube, sphere and cylinder in the starting and final images. A program finds the spot an object left and the spot it arrived at (the smaller of the two distances, so a missed detection does not look like a move). Reason-RFT names the moved object (its box closest to the spot left), gives the floor mapping for DS-L and DS-R, and gives the attribute steps (its saved answer). A fixed pipeline: Reason-RFT never calls the detector itself.",
    experiments:[["ID, 200 q: saved steps + detector move", 81.6, 76.1, "single answer", "+53 −10", "<0.001", null], ["DS-L, 200 q", 64.8, 64.9, "single answer", "+14 −11", "0.69", null], ["DS-R, 200 q", 63.1, 61.4, "single answer", "+27 −11", "0.014", null], ["All 600 q", 69.8, 67.5, "single answer", "+94 −32", "<0.001", null], ["…ceiling: correct move added", 80.6, 67.5, "single answer", "", "", null], ["Exact move added / false moves / missed", "36 / 23 / 147", null, "of 255 moves", "", "", null], ["Detected object count exact", "16–22%", null, "usually 1–4 too few", "", "", null]],
    final:"Mixed. +2.3 points over all 600 (significant), mostly from ID (+5.5); DS-R +1.7, DS-L flat. The go-on rule (beat the single answer on all three test sets) is not met. Few false moves, but most moves are missed because the detector misses objects; on DS-L and DS-R the camera mapping adds error. Next cheap fixes: lower detection threshold or a stronger detector.", code:["detect.ipynb", "detect/"], results:["detect/detect_out/report_pilot.json", "detect/detect_out/report_pilot_fixed_questions.jsonl", "detect/detect_out/detections.jsonl"] },
  { id:"known", tested:600, stage:"Cheap test", scope:"Same pilot and saved detections as Moves from a detector; no new GPU run (computed on the laptop, 2026-12-06).", title:"Known object count", verdict:"unp", parents:["detect"], edge:"detector misses objects", edgeWhy:"The detector found exactly the listed number of objects in only 16–22% of images, so most moves were missed. The question says how many objects there are.", date:"2026-12-06",
    summary:"Keep the N best detections per image (N = number of listed objects, boxes down to score 0.15), pair the objects of the two images one to one (Hungarian matching), and take the pair that moved farthest as the move. Everything else as in Moves from a detector.",
    experiments:[["ID, 200 q", 79.9, 76.1, "single answer", "+75 −38", "0.001", null], ["DS-L, 200 q", 62.9, 64.9, "single answer", "+7 −19", "0.029", null], ["DS-R, 200 q", 61.4, 61.4, "single answer", "+26 −34", "0.37", null], ["All 600 q", 68.1, 69.8, "Moves from a detector", "", "", null], ["Object count exact", "87–90%", null, "was 16–22%", "", "", null], ["Exact move added / false moves / missed", "39 / 85 / 126", null, "was 36 / 23 / 147", "", "", null]],
    final:"Negative. The count is now right in 90% of images, but the extra low-score boxes are often on the wrong spot, so every scene gets a large offset and false moves rise from 23 to 85. Worse than the fixed threshold on all three test sets. The detector's boxes, not the count, are the limit.", code:["detect.ipynb", "detect/"], results:["detect/detect_out/report_pilot.json", "detect/detect_out/report_pilot_known_questions.jsonl"] },
  { id:"stronger", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set; four detectors on the same 800 images. Move threshold and direction vectors chosen on one half, scored on the other. Run on Kaggle, 2026-12-06 (pilot detections about 1 h; OWLv2 large 3.5 s per image). The 800 test questions were not used: the test run was started and stopped.", title:"Stronger detector, detector floor map", verdict:"pro", parents:["detect"], edge:"objects missed, camera mapping off", edgeWhy:"The tiny detector found the listed number of objects in 16–22% of images (they are 160x120 pixels), and the DS-L/DS-R floor mapping was fitted on Reason-RFT's imprecise boxes.", date:"2026-12-06",
    summary:"Grounding DINO tiny and base, OWLv2 base and large. Per detector, the score threshold at which the number of boxes equals the number of listed objects in the most images; the main detector is the one with the highest such share (no answers used): OWLv2 large, 59.6% (tiny 25.6%). New: the floor mapping of DS-L and DS-R is fitted again on the detector's own boxes (boxes that are each other's nearest neighbour after the first mapping). Everything else as in Moves from a detector.",
    experiments:[["ID, 200 q: OWLv2 large, detector map", 86.1, 76.1, "single answer", "+77 −8", "<0.001", null], ["DS-L, 200 q", 67.4, 64.9, "single answer", "+34 −24", "0.24", null], ["DS-R, 200 q", 63.5, 61.4, "single answer", "+40 −25", "0.082", null], ["All 600 q", 72.3, 67.5, "single answer", "+151 −57", "<0.001", null], ["…same, Reason-RFT floor map", 70.9, 67.5, "single answer", "+99 −28", "<0.001", null], ["…Grounding DINO tiny, detector map", 71.9, 67.5, "single answer", "+160 −62", "<0.001", null], ["…Grounding DINO base, detector map", 72.3, 67.5, "single answer", "+156 −45", "<0.001", null], ["Exact move added / false moves / missed", "82 / 37 / 78", null, "of 255 moves", "", "", null], ["…tiny, Reason-RFT floor map (before)", "36 / 23 / 147", null, "of 255 moves", "", "", null]],
    final:"Beats the single answer on all three test sets (pilot), +4.8 points over all 600. Most of the gain comes from fitting the floor mapping on the detector's boxes (DS-L/DS-R separation 0.61 → 0.83), not from the detector: every detector lands at 71.6–72.3. Caveat: the detector-map variant was chosen after the tiny detector's pilot numbers were seen, so the pilot result is optimistic; it needs the 800 test questions to confirm. DS-L (p 0.24) and DS-R (p 0.08) gains are not yet significant. Grounding DINO base scores the same as OWLv2 large and is 4.5x faster.", code:["detect.ipynb", "detect/"], results:["detect/detect_out/report_pilot_detectors.json", "detect/detect_out/report_pilot_*_detector-map_questions.jsonl", "detect/detect_out/detections/"] },
  { id:"mark", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set; 2 arms x 600 answers, one arm per GPU. Run on Kaggle, 2026-12-06 (about 23 min). Numbers from the OWLv2 large boxes of detect/ (threshold 0.2): 3279 of 3744 listed objects numbered in the starting image, 3199 in the final one.", title:"Numbered objects (Set-of-Mark)", verdict:"unp", parents:["stronger"], edge:"the model cannot match objects across images", edgeWhy:"The images reach the model as about 24 visual tokens each, and it has to tell by eye which object in the final image is which. Reason-RFT gets 0 of 261 pilot moves right.", date:"2026-12-06",
    summary:"Both images upscaled 4x; every object carries its listed id number in both images, plus one sentence in the question. Reason-RFT answers as usual (same prompt, T=0.1): the model, not a program, decides the steps. Numbers placed without answers: detector boxes tied to the listed objects by colour (hue) and Reason-RFT's box position, final boxes by floor position and colour; an object without a confident match gets no number. Control arm: upscaled only.",
    experiments:[["ID, 200 q: numbered", 63.7, 76.1, "single answer", "+18 −85", "<0.001", null], ["DS-L, 200 q: numbered", 58.1, 64.9, "single answer", "+38 −78", "<0.001", null], ["DS-R, 200 q: numbered", 53.2, 61.4, "single answer", "+40 −82", "<0.001", null], ["All 600 q: numbered", 58.3, 67.5, "single answer", "+96 −245", "<0.001", null], ["All 600 q: upscaled only", 61.7, 67.5, "single answer", "+97 −206", "<0.001", null], ["All 600 q: numbered vs upscaled", 58.3, 61.7, "upscaled only", "+80 −135", "<0.001", null], ["Correct moves given (of 261)", "3", null, "single 0, upscaled 1", "", "", null], ["Moves given for an object that did not move", "30", null, "single 16, upscaled 25", "", "", null]],
    final:"Negative: the numbered arm loses on all three test sets (−9.2 points over all 600). Upscaling alone already costs 5.8 points: the model was trained on the small native images, and larger images shift it off its training distribution. The numbers cost another 3.3 points and barely help with moves (3 of 261 found, while false moves go from 16 to 30). Reason-RFT does not use the marks; the detector-driven program (Stronger detector) remains the better route for moves.", code:["mark.ipynb", "mark/"], results:["mark/mark_out/"] },
  { id:"colour", best:true, tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set; the saved OWLv2 large boxes of detect/ scored again (no model, Kaggle CPU session, 2026-12-06, about 2 min). Move threshold and direction vectors chosen on one half, scored on the other. Variant and go-on rule fixed before any score was seen; Stronger detector recomputed as the reference (72.3, matches).", title:"Colour-matched objects", verdict:"pro", parents:["stronger", "mark"], edge:"wrong object named; position-only pairing", edgeWhy:"Breakdown of the Stronger detector pilot (85 moves per test set). ID: the wrong object is named in 30 of 85 moves (20 of them with the right direction), because the moved box gets the id of the nearest Reason-RFT point, and those points are often far off. DS-L / DS-R: 41 and 33 moves missed (the move threshold has to be high, about 120, because objects are paired by floor position only and the view mapping is noisy), wrong object in 19 and 28, false moves 13 and 18. The colour + position labelling of Numbered objects placed the numbers correctly; only the model ignored them.", date:"2026-12-06",
    summary:"Same detector boxes and floor mapping as Stronger detector, but objects are identified by colour as well as position (mark/draw.py): starting boxes tied to the listed objects by colour (hue) and position, final boxes paired with the starting ones by mapped floor position and colour, allowing the colour changes in Reason-RFT's saved steps. The moved object is the paired object with the largest offset, named by its colour-matched id instead of the nearest Reason-RFT point. Cleaner pairs should allow a lower move threshold on DS-L and DS-R.",
    experiments:[["ID, 200 q: pair (main)", 87.4, 86.1, "Stronger detector", "+28 −12", "0.017", null], ["DS-L, 200 q", 67.9, 67.4, "Stronger detector", "+29 −27", "0.89", null], ["DS-R, 200 q", 66.9, 63.5, "Stronger detector", "+49 −18", "<0.001", null], ["All 600 q", 74.1, 72.3, "Stronger detector", "+106 −57", "<0.001", null], ["All 600 q vs single answer", 74.1, 67.5, "single answer", "+183 −57", "<0.001", null], ["…rename only (colour names, old pairing)", 73.0, 72.3, "Stronger detector", "+49 −19", "<0.001", null], ["Exact move added (of 255)", "135", null, "Stronger detector 82", "", "", null], ["Wrong object / missed / false moves", "31 / 57 / 51", null, "Stronger detector 71 / 78 / 37", "", "", null]],
    final:"Beats the single answer and Stronger detector on all three test sets (pilot): 74.1 over all 600 (+1.8 over Stronger detector, +6.6 over the single answer; ceiling with perfect moves 80.6). Exact moves 82 → 135: wrong-object moves drop from 71 to 31 and missed moves from 78 to 57, at the cost of more false moves (37 → 51). Colour naming alone (rename) gives +0.7; the rest is the colour-aware pairing, mostly on DS-R (+3.4). DS-L barely moves (+0.5, 35 moves still missed). Pilot only: the 800 test questions would confirm it.", code:["colour.ipynb", "colour/", "mark/draw.py"], results:["colour/colour_out/report_pilot.json", "colour/colour_out/report_pilot_pair_questions.jsonl", "colour/colour_out/report_pilot_rename_questions.jsonl"] },
  { id:"check", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set, on top of Colour-matched objects (same moves): the saved OWLv2 large boxes and the test images, no model. Kaggle CPU session, 2026-12-06, about 2 min. Rules fixed before any score was seen; for the check, objects are paired by floor position only (the claimed colours would bias it).", title:"Check attribute steps", verdict:"unp", parents:["colour"], edge:"Reason-RFT's extra attribute steps", edgeWhy:"After Colour-matched objects, Reason-RFT's own attribute steps cost more than the moves. On DS-L and DS-R it adds 134 and 151 steps that are not in the truth (ID 39), mostly (106 and 108) on objects that did not change at all: the other camera angle makes the same object look changed. Removing just these steps (oracle) would give DS-L 75.9 instead of 67.9, DS-R 76.5 instead of 66.9, ID 90.0 instead of 87.4. By type (DS-L / DS-R): shape 46 / 48, colour 37 / 34, size 30 / 29, material 21 / 40.", date:"2026-12-06",
    summary:"Colour-matched objects already pairs every object between the two images. Use the pairs to check Reason-RFT's attribute steps against the pixels and drop the ones the images contradict: change_color when the paired final box looks more like the old colour than the new one; change_size when the final box's size, relative to the other objects of the scene, has not changed the way the step says. Steps are only dropped, never added. Shape and material are left as they are (hard to see in boxes).",
    experiments:[["ID, 200 q: check (colour + size)", 86.6, 87.4, "Colour-matched", "+6 −9", "0.61", null], ["DS-L, 200 q", 68.6, 67.9, "Colour-matched", "+29 −19", "0.19", null], ["DS-R, 200 q", 66.6, 66.9, "Colour-matched", "+15 −16", "1.0", null], ["All 600 q", 74.0, 74.1, "Colour-matched", "+50 −44", "0.61", null], ["…colour steps only", 73.8, 74.1, "Colour-matched", "+24 −24", "1.0", null], ["…size steps only", 74.1, 74.1, "Colour-matched", "+33 −22", "0.18", null], ["Colour steps dropped: right / real change", "41 / 21", null, "of 62 dropped", "", "", null], ["Size steps dropped: right / real change", "39 / 21", null, "of 60 dropped", "", "", null]],
    final:"Negative: 74.0 vs 74.1 over all 600, and it loses on ID and DS-R, so the go-on rule (better on DS-L and DS-R, not worse on ID) fails. Only 122 steps were dropped, against about 320 extra steps on DS-L and DS-R; and one in three of the dropped steps was a real change (colour 21 of 62, size 21 of 60). Box colour and box height in 160x120 images are too noisy to overrule the model: a real change dropped costs as much as an extra step removed gains. Shape and material, most of the extra steps, are not checked at all.", code:["colour.ipynb", "colour/"], results:["colour/colour_out/report_pilot.json", "colour/colour_out/report_pilot_check_questions.jsonl", "colour/colour_out/report_pilot_check-colour_questions.jsonl", "colour/colour_out/report_pilot_check-size_questions.jsonl"] },
  { id:"align", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set, same pairs as Colour-matched objects: the saved OWLv2 large boxes and the test images, no model. Kaggle CPU session, 2026-12-06, about 2 min. Rule fixed before any score was seen.", title:"Per-scene alignment", verdict:"unp", parents:["colour"], edge:"missed moves from map noise", edgeWhy:"After Colour-matched objects the moves still lose 6.5 points against perfect moves. The largest part is missed moves: 3.3 points over all 600 (DS-L 35 missed, 5.7 points; DS-R 16, 2.8 points), plus 1.3 points of false moves. One floor mapping per camera view, fitted over all scenes, leaves objects that did not move shifted by tens of units, so the move threshold had to be 125–185 on DS-L (ID 65–80): smaller real moves are missed and noise above it becomes false moves.", date:"2026-12-06",
    summary:"Same pairs as Colour-matched objects (colour + position), but each object's offset is measured after a correction fitted on the other objects of the same scene: an affine map from the mapped final positions to the starting positions, fitted on the other pairs (leave one out, 4 or more other pairs; with fewer, only the scene's median shift is removed). The moved object cannot distort its own fit, and the camera noise shared by the scene cancels out, so the offsets of unmoved objects should shrink and a lower move threshold should catch the missed moves.",
    experiments:[["ID, 200 q: align", 84.2, 87.4, "Colour-matched", "+1 −29", "<0.001", null], ["DS-L, 200 q", 67.1, 67.9, "Colour-matched", "+19 −24", "0.54", null], ["DS-R, 200 q", 66.2, 66.9, "Colour-matched", "+15 −25", "0.15", null], ["All 600 q", 72.5, 74.1, "Colour-matched", "+35 −78", "<0.001", null], ["Exact moves (of 255)", "98", null, "Colour-matched 135", "", "", null], ["Wrong object / missed / false moves", "82 / 44 / 53", null, "Colour-matched 31 / 57 / 51", "", "", null], ["Separation move vs none (AUC)", "0.882", null, "Colour-matched 0.877", "", "", null]],
    final:"Negative: 72.5 vs 74.1 over all 600, worse on all three test sets (ID −3.2). Missed moves fell (57 → 44), but moves given to the wrong object more than doubled (31 → 82). Leaving out only the object being measured does not protect the fit: when another object is measured, the moved object is among the pairs the correction is fitted on, bends the affine map, and makes an unmoved object look moved. Separation of moves from no-moves barely changed (AUC 0.877 → 0.882). A robust fit that leaves out the moved candidate as well (e.g. RANSAC, or fit without the two largest offsets) would be needed.", code:["colour.ipynb", "colour/"], results:["colour/colour_out/report_pilot.json", "colour/colour_out/report_pilot_align_questions.jsonl"] },
  { id:"robust", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set, same pairs as Colour-matched objects: the saved OWLv2 large boxes and the test images, no model. Kaggle CPU session, 2026-12-06, about 2 min. Rule fixed before any score was seen.", title:"Robust per-scene alignment", verdict:"unp", parents:["align"], edge:"the moved object bent the fit", edgeWhy:"Per-scene alignment cut missed moves (57 → 44) but gave 82 moves to the wrong object (31 before): when an unmoved object was measured, the moved object was among the pairs the affine correction was fitted on, bent it, and made the unmoved object look moved. The 6-number affine map was also loose with 4–5 pairs.", date:"2026-12-06",
    summary:"Same pairs as Colour-matched objects. Per scene, one correction is fitted with the moved object kept out: a similarity map (scale, rotation, shift; 4 numbers) from the mapped final positions to the starting positions, fitted on all pairs, then the pair with the largest leftover is dropped and the map fitted again, up to 2 times (at least 3 pairs kept). Every object's offset is measured against this trimmed fit. With fewer than 4 pairs only the median shift is removed, as in Colour-matched objects.",
    experiments:[["ID, 200 q: robust", 84.4, 87.4, "Colour-matched", "+1 −19", "<0.001", null], ["DS-L, 200 q", 68.3, 67.9, "Colour-matched", "+23 −17", "0.43", null], ["DS-R, 200 q", 65.7, 66.9, "Colour-matched", "+10 −17", "0.25", null], ["All 600 q", 72.8, 74.1, "Colour-matched", "+34 −53", "0.053", null], ["Exact moves (of 255)", "115", null, "Colour-matched 135; align 98", "", "", null], ["Wrong object / missed / false moves", "46 / 53 / 49", null, "Colour-matched 31 / 57 / 51", "", "", null], ["Separation move vs none (AUC)", "0.834", null, "Colour-matched 0.877", "", "", null]],
    final:"Negative: 72.8 vs 74.1 over all 600; better only on DS-L (+0.4), worse on ID (−2.9) and DS-R (−1.3). Keeping the moved object out of the fit halved the wrong-object damage of Per-scene alignment (82 → 46), but any per-scene correction still adds noise: moves and no-moves separate worse (AUC 0.877 → 0.834), even on ID where the camera is the same and the mapping is exact. With about 6 objects a scene, fitting even 4 numbers per scene is noisier than the camera error it removes. The remaining missed moves on DS-L are not a camera-mapping problem.", code:["colour.ipynb", "colour/"], results:["colour/colour_out/report_pilot.json", "colour/colour_out/report_pilot_robust_questions.jsonl"] },
  { id:"learned", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set, moves as in Colour-matched objects. Training: the first 1500 questions of Reason-RFT's own TRANCE training file (centre view only; 3000 images read out of the dataset's zip), OWLv2 large boxes on them, ResNet-18 trained 8 epochs (26 s). Kaggle GPU T4 x2, 2026-12-06, about 1.5 h (almost all detection). Rule fixed before any score was seen.", title:"Learned attribute checker", verdict:"neu", parents:["colour", "check"], edge:"hand-set pixel rules too noisy", edgeWhy:"The largest remaining loss after Colour-matched objects is Reason-RFT's invented attribute changes on the other camera views (about 7 points; DS-L 134 and DS-R 151 extra steps). Check attribute steps tried fixed rules on box colour and box height and dropped one real change for every two invented ones: too noisy in 160x120 images. A model trained on the objects' appearance should read them better.", date:"2026-12-06",
    summary:"A small image classifier (ResNet-18, ImageNet weights, plus the box's height, width and bottom) on 64x64 object crops with four outputs: shape, size, colour, material. Labels come free from the training questions: listed objects with a unique colour are tied to detector boxes by colour, and applying the true answer gives the final attributes (7234 training crops). The test questions are never used. At test time each paired object (paired by floor position only) is classified in both images. Main (learned): drop Reason-RFT's attribute step if the classifier gives the listed value probability at least 0.8 in the final image. Second (learned add): also add a change it sees with probability at least 0.9.",
    experiments:[["ID, 200 q: learned", 86.9, 87.4, "Colour-matched", "+12 −12", "1.0", null], ["DS-L, 200 q", 69.6, 67.9, "Colour-matched", "+33 −17", "0.033", null], ["DS-R, 200 q", 70.0, 66.9, "Colour-matched", "+40 −10", "<0.001", null], ["All 600 q", 75.5, 74.1, "Colour-matched", "+85 −39", "<0.001", null], ["All 600 q: learned add", 76.2, 74.1, "Colour-matched", "+111 −68", "0.002", null], ["Held-out training crops (shape / size / colour / material)", "94.8 / 93.9 / 92.2 / 94.6", null, "", "", "", null], ["Test starting objects vs listed (shape / size / colour / material)", "95.7 / 96.1 / 98.7 / 95.1", null, "", "", "", null], ["Steps dropped: invented / real change", "158 / 25", null, "Check attribute steps 80 / 42", "", "", null], ["Steps added (learned add): right / wrong", "50 / 121", null, "", "", "", null]],
    final:"Mixed: best score so far over all 600 (75.5, +1.4 over Colour-matched, +85 −39, p < 0.001; learned add 76.2), with clear gains on DS-L (+1.7) and DS-R (+3.0). But the go-on rule fixed in advance is not met: ID is 0.4 lower (86.9 vs 87.4, +12 −12). The classifier drops 6 invented steps for every real change it drops (fixed pixel rules: 2 to 1). Adding changes it sees is less clean (121 of 171 added steps wrong) but still gains on DS. The remaining ID loss comes from the few real changes dropped.", code:["learned.ipynb", "learned/"], results:["learned/learned_out/"] },
  { id:"views", tested:600, stage:"Cheap test", scope:"ST-2B-RFT, the same 200-question pilot per test set. Training: learned/'s 7234 centre crops plus the left and right final images of 1500 samples of the original TRANCE dataset (Kaggle silverhugh/trance, train split only; every 300th of the first 500k, scenes in any Reason-RFT ST file skipped). Kaggle GPU T4 x2, interactive session, 2026-12-07, about 1.6 h (mostly detection). Rule fixed before any score was seen.", title:"Learned checker, all views", verdict:"unp", parents:["learned"], edge:"trained on the centre view only", edgeWhy:"Learned attribute checker's crops all come from the centre camera (Reason-RFT's training images are centre view only), but in DS-L and DS-R it reads final images from the left or right camera. Its accuracy there was never measured, and its 0.8 confidence may not hold on those views (25 real changes dropped).", date:"2026-12-07",
    summary:"Retrain the same ResNet-18 checker with side-view crops: TRANCE's metadata gives every object's final attributes, and objects of unique colour are tied to OWLv2 boxes by colour. Same rules as Learned attribute checker (drop at 0.8, add at 0.9). Go on if (1) learned beats Colour-matched over all 600 and on DS-L and DS-R and is not worse on ID, and (2) held-out accuracy on L and R crops is higher than the centre-only checker's.",
    experiments:[["ID, 200 q: all views", 87.3, 86.9, "centre-only checker", "+3 −2", "1.0", null], ["DS-L, 200 q", 68.1, 69.6, "centre-only checker", "+4 −15", "0.019", null], ["DS-R, 200 q", 68.7, 70.0, "centre-only checker", "+7 −22", "0.008", null], ["All 600 q", 74.7, 75.5, "centre-only checker", "+14 −39", "0.001", null], ["All 600 q vs Colour-matched", 74.7, 74.1, "Colour-matched", "+63 −35", "0.006", null], ["All 600 q: all views, learned add", 75.6, 76.2, "centre-only learned add", "", "", null], ["Held-out L / R crops, mean over 4 attributes", 72.8, 73.2, "centre-only checker", "", "", null], ["…colour, L / R", "65.9 / 65.2", null, "centre-only 66.2 / 65.5", "", "", null], ["Held-out C crops (shape / size / colour / material)", "94.9 / 93.7 / 91.4 / 94.2", null, "", "", "", null]],
    final:"Negative: worse than the centre-only checker (74.7 vs 75.5 over all 600), and neither go-on rule is met. Training on side-view crops did not raise accuracy on held-out side-view crops at all (about 73% for both checkers, against 94% on centre crops). Colour is only 65% although boxes were tied to objects by colour, which suggests the side-view labels are noisy (not checked yet), so this does not settle whether good side-view training data would help.", code:["views/", "views.ipynb"], results:["views/views_out/"] },
  { id:"vote", tested:0, stage:"Planned", scope:"Not run yet. Needs 5 answers at T=0.7 per question.", title:"Vote on steps", verdict:"idea", parents:["base"], edge:"too many steps on other views", edgeWhy:"On DS-L and DS-R the answers are often longer than the truth, and the scorer divides by the longer list. Steps that only one of several answers contains are likely wrong.", date:"2026-12-06",
    summary:"Sample 5 answers at T=0.7. Keep the attribute steps that most answers agree on, or pick the answer with the best expected score against the others under the authors' scorer (minimum Bayes risk).",
    experiments:[["Not run", "—", null, "", "", "", null]],
    final:"Not tested yet. Expected to help mostly on DS-L and DS-R.", code:[], results:[] },
  { id:"lav", tested:0, stage:"Planned", scope:"Not run. Its move half (Locate and align) failed the cheap test, so it is on hold.", title:"Locate, Align, Vote", verdict:"idea", parents:["locate", "vote"], edge:"combine", edgeWhy:"The two ideas fix different errors: moves and extra attribute steps.", date:"2026-12-06",
    summary:"Final answer = voted attribute steps + the move found by Locate and align. Thresholds and the direction mapping chosen on the pilot, then fixed for the 800 test questions. Main comparison: against the majority vote of 5, sign test.",
    experiments:[["Not run", "—", null, "", "", "", null]],
    final:"On hold: without a working move finder it reduces to Vote on steps.", code:[], results:[] }
];
