"""Domain constants shared across the app."""

METRICS: dict[str, str] = {
    "daioe_genai": "🧠 Generative AI",
    "daioe_allapps": "📚 All Applications",
    "daioe_stratgames": "♟️ Strategy Games",
    "daioe_videogames": "🎮 Video Games (Real-Time)",
    "daioe_imgrec": "📽️🔎 Image Recognition",
    "daioe_imgcompr": "🧩🖼️ Image Comprehension",
    "daioe_imggen": "🖌️🖼️ Image Generation",
    "daioe_readcompr": "📖 Reading Comprehension",
    "daioe_lngmod": "✍️🤖 Language Modeling",
    "daioe_translat": "🌐🔤 Translation",
    "daioe_speechrec": "🗣️🎙️ Speech Recognition",
}

AI_WAVG_COLS: list[str] = [f"{metric}_wavg" for metric in METRICS]

AI_LABELS: dict[str, str] = {f"{k}_wavg": v for k, v in METRICS.items()}

AI_LEVEL_COLS: list[str] = [c.replace("_wavg", "_Level_Exposure") for c in AI_WAVG_COLS]
AI_PCTL_COLS: list[str] = [f"pctl_{c}" for c in AI_WAVG_COLS]

EXPOSURE_LABELS: dict[int, str] = {
    1: "Very Low",
    2: "Low",
    3: "Medium",
    4: "High",
    5: "Very High",
}

LEVEL_LABELS: dict[str, str] = {
    "SSYK1": "SSYK 1 - Major groups",
    "SSYK2": "SSYK 2 - Sub-major groups",
    "SSYK3": "SSYK 3 - Minor groups",
    "SSYK4": "SSYK 4 - Unit groups",
}

# SCB only reports ages 65-69 from 2023. The app leaves that band out, so all
# years are comparable; the Download tab offers the full dataset.
UNREPORTED_AGE_BAND: str = "065-69"
SENIOR_IN_DATASET: str = "Senior (50+)"
SENIOR_IN_APP: str = "Senior (50-64)"

AGE_ORDER: list[str] = [
    "Early Career 1 (16-24)",
    "Early Career 2 (25-29)",
    "Developing (30-34)",
    "Mid-Career 1 (35-39)",
    "Mid-Career 1 (40-44)",
    "Mid-Career 2 (45-49)",
    SENIOR_IN_APP,
]

FIRST_COLS: list[str] = [
    "level",
    "ssyk_code",
    "occupation",
    "year",
    "sex",
    "age",
    "age_group",
    "count",
    "weight_sum",
    "chg_1y",
    "chg_3y",
    "chg_5y",
    "pct_chg_1y",
    "pct_chg_3y",
    "pct_chg_5y",
]
