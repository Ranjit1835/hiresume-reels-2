from engine_cards import *

# Terminal is real: Python 3 + tiktoken cl100k_base, run on 2026-12-09.
# zero.txt = "Label the review as positive or negative.\nReview: Arrived late and cold.\nLabel:"            -> 18 tokens
# few.txt  = "Label the review as positive or negative.\nReview: Loved it.\nLabel: positive\n
#             Review: Broke in a day.\nLabel: negative\nReview: Arrived late and cold.\nLabel:"           -> 39 tokens
SPEC = {
    "title": "DAY 08/30 · FEW-SHOT", "tag": "AI ENGINEER", "voice": "af_heart", "speed": 1.08, "music_seed": 9,
    "cards": [
        {"id": "hook", "type": "hero", "x": 0, "y": 0, "zoom": 1.12,
         "p": {"label": "DAY 08 / 30  ·  /few-shot", "lines": ["Wrong format", "every time?", "Show it."], "size": 96}},
        {"id": "shots", "type": "list", "x": 720, "y": 760, "counter": "01 / 03", "zoom": 1.1,
         "p": {"label": "CONCEPT 01 · /shots", "title": "Zero, one, few", "at": 1.0, "gap": 1.5,
               "rows": [("ZERO-SHOT", "instruction only"), ("ONE-SHOT", "+ one example"), ("FEW-SHOT", "+ a few examples")]}},
        {"id": "prompt", "type": "list", "x": -40, "y": 1520, "counter": "02 / 03", "zoom": 1.1,
         "p": {"label": "CONCEPT 02 · /prompt", "title": "What it looks like", "at": 1.4, "gap": 1.8,
               "rows": [("EX 1", "\"Loved it.\" → positive"), ("EX 2", "\"Broke in a day.\" → negative"), ("NEW", "\"Arrived late…\" → ?")]}},
        {"id": "cost", "type": "compare", "x": 720, "y": 2280, "counter": "03 / 03", "zoom": 1.1,
         "p": {"label": "CONCEPT 03 · /cost", "title": "Examples cost tokens",
               "rows": [("ZERO-SHOT", "instruction + review", 18), ("FEW-SHOT", "+ 2 labeled examples", 39)],
               "foot": "GPT-4 tokenizer (cl100k_base)", "foot_at": 2.5}},
        {"id": "py", "type": "term", "x": -20, "y": 3040, "zoom": 1.1,
         "p": {"label": "python3", "speed": 62, "start": .3,
               "lines": [(">>> import tiktoken", AMB), (">>> enc = tiktoken.get_encoding('cl100k_base')", AMB),
                         (">>> zero = open('zero.txt').read()", AMB), (">>> few = open('few.txt').read()", AMB),
                         (">>> len(enc.encode(zero))", AMB), ("18", ACC), (">>> len(enc.encode(few))", AMB), ("39", ACC)]}},
        {"id": "iq", "type": "question", "x": 720, "y": 3800, "zoom": 1.1,
         "p": {"q": ["Few-shot or", "fine-tuning?"],
               "a": ["Start few-shot: no training.", "Fine-tune if it won't fit."], "a_beat": 1}},
        {"id": "cta", "type": "cta", "x": 0, "y": 4560, "zoom": 1.1,
         "p": {"kicker": "TOMORROW · DAY 09 / 30", "big": "FAKE FACTS", "pill": "Follow for all 30 days"}},
    ],
    "beats": [
        {"card": "hook", "vo": "Your AI keeps getting the format wrong. You never showed it an example.",
         "tts": "Your A.I. keeps getting the format wrong. You never showed it an example.", "pad": .3},
        {"card": "shots", "vo": "Zero-shot is just the instruction. One-shot adds one example. Few-shot adds a few, and the model copies the pattern. No training needed.",
         "tts": "Zero shot, is just the instruction. One shot adds one example. Few shot adds a few, and the model copies the pattern. No training needed.", "pad": .4},
        {"card": "prompt", "vo": "In practice: two labeled reviews show the exact format. Then the new review, and the model continues the pattern.", "pad": .5},
        {"card": "cost", "vo": "The catch: examples are sent on every call. Here they take the prompt from 18 tokens to 39.",
         "tts": "The catch. Examples are sent on every call. Here, they take the prompt from eighteen tokens, to thirty nine.", "pad": .5},
        {"card": "py", "vo": "Check it yourself with tiktoken. Zero-shot, 18 tokens. Few-shot, 39. More than double.",
         "tts": "Check it yourself, with tick token. Zero shot, eighteen tokens. Few shot, thirty nine. More than double.", "pad": 2.0},
        {"card": "iq", "vo": "Interview question: few-shot prompting, or fine-tuning?",
         "tts": "Interview question. Few shot prompting, or fine tuning?", "pad": .4},
        {"card": "iq", "vo": "Start with few-shot. No training, and you can change it instantly. Fine-tune when you need more examples than fit in the prompt.",
         "tts": "Start with few shot. No training, and you can change it instantly. Fine tune, when you need more examples than fit in the prompt.",
         "first": False, "pad": .5},
        {"card": "cta", "vo": "Tomorrow, day nine: hallucinations. Why AI makes things up. Follow for all 30 days.",
         "tts": "Tomorrow, day nine. Hallucinations. Why A.I. makes things up. Follow, for all thirty days.", "pad": .6},
    ],
}
