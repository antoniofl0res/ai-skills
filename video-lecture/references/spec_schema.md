# Lecture Specification Schema (`lecture.json`)

This reference documents the JSON input specification consumed by `scripts/lecture_studio.py`. All built-in layouts are declarative; custom data-driven animations can additionally be supplied via `--custom-scenes <file.py>`.

---

## Top-Level Structure

```json
{
  "meta": {
    "course": "Foundations of Statistical Simulation",
    "subtitle": "From Generative Models to Estimation",
    "institution": "Department of Quantitative Methods",
    "module": "Module 01",
    "year": "2027",
    "language": "en",
    "surtitles_lang_code": "eng",
    "theme": "editorial-crimson",
    "voice": "Aoede",
    "style_prompt": "Narrate clearly and warmly at a natural university lecture pace: "
  },
  "scenes": [
    {
      "id": "S01",
      "act": 0,
      "section_tag": "MODULE 01 · INTRODUCTION",
      "title": "Why simulate before analyzing real data?",
      "visual_type": "cover",
      "layout": { ... },
      "beats": [
        {
          "tts": "Welcome to Module one. Before fitting statistical models to real records, we will learn why building a synthetic world first tests our assumptions directly.",
          "sub": "Welcome to Module 01: why building a synthetic world first tests statistical assumptions directly."
        }
      ]
    }
  ]
}
```

### `meta` Fields

| Field | Required | Description |
| :--- | :---: | :--- |
| `course` | Yes | Course or series title shown in the top header bar. |
| `title` | No | Overall lecture title used in MP4 metadata and script header. |
| `subtitle` | No | Optional subtitle shown in the footer or cover card. |
| `institution` | No | Short organization/department label for header/footer (omit or leave `""` if none). |
| `module` | No | Module/chapter tag (e.g., `"Module 01"`). |
| `year` | No | Year or term tag (e.g., `"2027"`). |
| `language` | No | BCP-47 / ISO code (`"en"`, `"pt-BR"`, `"es"`, `"fr"`). Defaults to `"en"`. |
| `subtitles_lang_code` | No | 3-letter ISO-639-2 code for MP4 soft subtitle track (`"eng"`, `"por"`, `"spa"`). Defaults to `"eng"`. |
| `theme` | No | Built-in palette name (`editorial-crimson`, `academic-slate`, `ocean-teal`, `forest-sage`, `monochrome-ink`) or custom hex dict (see below). |
| `voice` | No | Narrator voice name (`Aoede`, `Kore`, `Puck`, `Charon` for Gemini; `alloy`, `nova`, `onyx` for OpenAI; `en-US-AriaNeural` for `edge-tts`). |
| `style_prompt` | No | Prosody/persona instruction prepended for instruction-aware TTS models (Gemini / `gpt-4o-mini-tts`). |
| `acts_count` | No | Number of progress indicator dots in the slide footer (default `5`; set `0` to hide). |

### Custom Theme Override (`meta.theme` as Object)

```json
"theme": {
  "primary": "#1B4F72",
  "secondary": "#154360",
  "header": "#2E86C1",
  "muted": "#5DADE2",
  "tint": "#EBF5FB",
  "pale": "#D6EAF8"
}
```

---

## Built-In Declarative `visual_type` Layouts

Every scene specifies `"visual_type"` and a `"layout"` object. Items accept `"beat": <0-based beat index>` and optional `"offset": <seconds>` to control exact beat-synced animation timing.

### 1. `cover`
Title slide with eyebrow pill, main title, lead summary, bottom objective card, and optional right-hand roadmap rail.
```json
"visual_type": "cover",
"layout": {
  "eyebrow": "MODULE 01 · VIDEO LECTURE",
  "lead": "How explicit data-generating processes let researchers benchmark statistical estimators against known truth.",
  "objective_title": "LEARNING OBJECTIVES",
  "objective_text": "Specify a generative process, inspect synthetic plausibility, and measure bias versus sampling error.",
  "roadmap_title": "LECTURE ROADMAP",
  "roadmap_beat": 1,
  "roadmap": [
    {"num": "01", "title": "Generative workflow", "desc": "Build and check synthetic data"},
    {"num": "02", "title": "Causal graphs", "desc": "Confounders, mediators, colliders"},
    {"num": "03", "title": "Monte Carlo evaluation", "desc": "Bias vs. random sampling noise"}
  ]
}
```

### 2. `two_column`
Mirrored or side-by-side comparison tracks with column banners and beat-synced cards.
```json
"visual_type": "two_column",
"layout": {
  "intro": "Optional single-line framing text across the top.",
  "left_header": "TRACK 1 · APPLIED DECISIONS",
  "right_header": "TRACK 2 · METHODOLOGICAL RIGOR",
  "rows": [
    {
      "beat": 1,
      "left":  {"title": "Scenario testing", "text": "Compare policy alternatives before rollout."},
      "right": {"title": "Known ground truth", "text": "Judge estimators directly against true parameters."}
    }
  ]
}
```

### 3. `card_grid`
`2x2`, `1x3`, or `2x3` structured cards with optional pills, sublabels, and beat-synced entrances.
```json
"visual_type": "card_grid",
"layout": {
  "intro": "Four primary simulation families used across empirical sciences.",
  "columns": 2,
  "cards": [
    {
      "beat": 1,
      "pill": "FAMILY 01",
      "accent": "primary",
      "title": "Monte Carlo study-design simulations",
      "sections": [
        {"label": "WHAT IS MODELLED", "text": "Synthetic samples drawn from an explicit DGP."},
        {"label": "TYPICAL QUESTIONS", "text": "Does an estimator stay unbiased under missing data?"}
      ]
    }
  ],
  "banner": {
    "beat": 3,
    "tag": "KEY PRINCIPLE",
    "text": "Optional full-width synthesis banner anchored at the bottom of the slide."
  }
}
```

### 4. `table_callouts`
Clean editorial table on top (or left) paired with beat-synced callout cards below (or right).
```json
"visual_type": "table_callouts",
"layout": {
  "table_title": "SUMMARY OF ELEMENTAL GRAPH JUNCTIONS",
  "headers": ["Structure", "Pattern", "Default", "Conditioned", "Action"],
  "col_widths": [0.16, 0.16, 0.18, 0.18, 0.32],
  "rows": [
    ["Fork", "T <- C -> Y", "Open", "Blocked", "Confounder: adjust"],
    ["Pipe", "T -> M -> Y", "Open", "Blocked", "Mediator: do not adjust"]
  ],
  "callouts": [
    {
      "beat": 1,
      "pill": "RULE 1",
      "title": "Directional separation",
      "bullets": [
        {"lead": "Condition A:", "text": "Fork or pipe middle node is in Z."},
        {"lead": "Condition B:", "text": "Collider and its descendants are excluded from Z."}
      ]
    }
  ]
}
```

### 5. `process_flow`
Vertical or horizontal numbered step cards linked by arrows, optionally paired with a right-hand summary card or custom figure.
```json
"visual_type": "process_flow",
"layout": {
  "direction": "vertical",
  "steps": [
    {"beat": 0, "num": "1", "title": "SPECIFY MECHANISM", "text": "State causal direction and target estimand."},
    {"beat": 1, "num": "2", "title": "SIMULATE SYNTHETIC DATA", "text": "Generate observations with fixed random seed."},
    {"beat": 2, "num": "3", "title": "CHECK PLAUSIBILITY", "text": "Verify ranges and distributions before fitting."},
    {"beat": 3, "num": "4", "title": "VALIDATE RECOVERY", "text": "Confirm estimator recovers true parameters."}
  ],
  "side_card": {
    "beat": 3,
    "pill": "VALIDATION GATE",
    "title": "Why order matters",
    "text": "If a statistical model fails on synthetic data whose truth you wrote, do not apply it to empirical records."
  }
}
```

### 6. `dag`
Declarative causal/network diagram with normalized `[0.0–1.0]` node coordinates within the diagram box, double-bordered conditioned nodes, solid/dashed/curved arrows, surgical `X` markers, and a bottom callout.
```json
"visual_type": "dag",
"layout": {
  "nodes": [
    {"id": "sev", "x": 0.50, "y": 0.18, "title": "Baseline severity", "subtitle": "Confounder (40%)", "style": "tint", "conditioned": true, "beat": 1},
    {"id": "trt", "x": 0.20, "y": 0.62, "title": "Treatment", "subtitle": "Binary exposure", "style": "neutral", "beat": 0},
    {"id": "out", "x": 0.80, "y": 0.62, "title": "Clinical outcome", "subtitle": "Continuous score", "style": "neutral", "beat": 0}
  ],
  "edges": [
    {"from": "trt", "to": "out", "label": "True effect: -1.0", "style": "solid", "beat": 0, "offset": 1.0},
    {"from": "sev", "to": "trt", "label": "83% vs. 17%", "style": "dashed_accent", "beat": 2},
    {"from": "sev", "to": "out", "label": "+2.0 points", "style": "dashed_accent", "beat": 2, "offset": 1.5}
  ],
  "banner": {
    "beat": 3,
    "pill": "BACKDOOR PATH",
    "text": "Adjusting for baseline severity blocks Treatment <- Severity -> Outcome and recovers the true effect."
  }
}
```

### 7. `code_walkthrough`
Left-hand syntax-styled code card with beat-synced highlight bands + right-hand console output, horizontal estimator comparison bars, and takeaway card.
```json
"visual_type": "code_walkthrough",
"layout": {
  "code_pill": "CODE 1 · R SIMULATION",
  "lines": [
    "set.seed(2027); n <- 10000",
    "severe  <- rbinom(n, 1, 0.40)",
    "treat   <- rbinom(n, 1, ifelse(severe == 1, 0.83, 0.17))",
    "outcome <- -1.0 * treat + 2.0 * severe + rnorm(n, 0, 3)",
    "naive    <- mean(outcome[treat == 1]) - mean(outcome[treat == 0])",
    "adjusted <- coef(lm(outcome ~ treat + severe))['treat']"
  ],
  "highlights": [
    {"beat": 0, "start_line": 0, "end_line": 1},
    {"beat": 1, "start_line": 1, "end_line": 4},
    {"beat": 2, "start_line": 4, "end_line": 6}
  ],
  "console": {
    "beat": 3,
    "title": "CONSOLE OUTPUT",
    "lines": ["truth = -1.00   naive = +0.36   adjusted = -0.95"]
  },
  "bars": {
    "beat": 3,
    "offset": 1.0,
    "title": "ESTIMATOR COMPARISON",
    "min_val": -1.3,
    "max_val": 0.6,
    "truth_val": -1.0,
    "items": [
      {"label": "Truth", "val": -1.00, "style": "secondary"},
      {"label": "Naive", "val": 0.36, "style": "primary", "note": "+0.36 (wrong sign!)"},
      {"label": "Adjusted", "val": -0.95, "style": "dark"}
    ]
  }
}
```

### 8. `takeaways`
Numbered stack of 3–6 key takeaways on the left paired with 1–2 resource/exercise/next-step cards on the right.
```json
"visual_type": "takeaways",
"layout": {
  "items": [
    {"beat": 0, "num": "01", "lead": "Build the world first:", "text": "Validate estimators on synthetic data with known ground truth."},
    {"beat": 1, "num": "02", "lead": "Repeat to separate bias from noise:", "text": "Random error averages out across replicates; systematic bias persists."}
  ],
  "side_cards": [
    {
      "beat": 1,
      "style": "light",
      "pill": "PRACTICE EXERCISES",
      "bullets": [
        {"lead": "Exercise 1:", "text": "Vary sample size from 50 to 2,000 and measure interval coverage."}
      ]
    }
  ]
}
```
