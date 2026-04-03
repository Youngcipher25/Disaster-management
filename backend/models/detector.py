"""
Disaster classifier — TF-IDF + Multinomial Naive Bayes.

Trained at import time on a synthetic corpus (~30 examples per class).
Falls back to keyword matching if sklearn is unavailable.
"""

from __future__ import annotations

import logging
from typing import Dict

log = logging.getLogger(__name__)

# ──── Training corpus ────────────────────────────────────────────────────────
_CORPUS = [
    # ── FIRE ──────────────────────────────────────────
    ("There is a massive fire spreading through the factory area", "FIRE"),
    ("Building engulfed in flames and thick black smoke", "FIRE"),
    ("Wildfire approaching residential neighbourhood rapidly", "FIRE"),
    ("Smoke billowing from the upper floors of the building", "FIRE"),
    ("Inferno has broken out in the warehouse district", "FIRE"),
    ("Arson suspected as fire engulfs multiple homes", "FIRE"),
    ("Forest fire out of control and spreading east", "FIRE"),
    ("Firestorm caused by dry winds and high temperatures", "FIRE"),
    ("Combustion in the chemical plant releasing toxic fumes", "FIRE"),
    ("Burning debris falling from the high rise", "FIRE"),
    ("Blaze raging uncontrolled near the fuel depot", "FIRE"),
    ("Fire trucks responding to multi-alarm fire downtown", "FIRE"),
    ("Flames visible from kilometres away at the refinery", "FIRE"),
    ("Small kitchen fire has spread to the entire floor", "FIRE"),
    ("Electrical fire started in the basement of the school", "FIRE"),
    ("Grass fire moving quickly across the open fields", "FIRE"),
    ("Vehicle fire on the highway causing explosions", "FIRE"),
    ("Multiple fires reported after the explosion", "FIRE"),
    ("A raging fire at the market is threatening nearby buildings", "FIRE"),
    ("Residents evacuated due to approaching bushfire", "FIRE"),
    ("Emergency fire alert issued for the industrial zone", "FIRE"),
    ("Flames spreading despite firefighting efforts", "FIRE"),
    ("Structure fully involved in fire", "FIRE"),
    ("Thick smoke reducing visibility to zero on the road", "FIRE"),
    ("Firefighters battling blaze at the apartment complex", "FIRE"),
    # extras for variety
    ("Major fire incident in the shopping complex area", "FIRE"),
    ("Fire has reached the third alarm level", "FIRE"),
    ("Uncontrolled blaze threatens the power station", "FIRE"),

    # ── FLOOD ─────────────────────────────────────────
    ("River has overflowed its banks causing severe flooding", "FLOOD"),
    ("Streets completely submerged in rising water", "FLOOD"),
    ("Flash flood warning issued for the low-lying areas", "FLOOD"),
    ("Homes inundated as dam releases excess water", "FLOOD"),
    ("Water level rising rapidly in the canal", "FLOOD"),
    ("Flooding has cut off access to the village", "FLOOD"),
    ("Waterlogging in the city after heavy overnight rain", "FLOOD"),
    ("Storm surge pushing seawater into coastal homes", "FLOOD"),
    ("Deluge of rain causing urban flooding across the district", "FLOOD"),
    ("Overflowing drains flooding the subway tunnels", "FLOOD"),
    ("Cars swept away by flash flood waters", "FLOOD"),
    ("Severe inundation reported in the eastern suburbs", "FLOOD"),
    ("Tsunami warning after undersea earthquake detected", "FLOOD"),
    ("Residents trapped on rooftops due to rising flood levels", "FLOOD"),
    ("River at dangerous levels and expected to breach soon", "FLOOD"),
    ("Low areas submerged under three feet of standing water", "FLOOD"),
    ("Flood relief operations underway in the affected region", "FLOOD"),
    ("Heavy monsoon rains causing widespread flooding", "FLOOD"),
    ("Dam spillway opened flooding downstream areas", "FLOOD"),
    ("Rescue boats deployed as floodwaters continue to rise", "FLOOD"),
    ("Underground parking completely flooded", "FLOOD"),
    ("Drainage system collapsed under the heavy rainfall", "FLOOD"),
    ("Coastal flooding due to unusually high tides", "FLOOD"),
    ("Major highway closed due to flood water on the road", "FLOOD"),
    ("Embankment breached causing water to flood farmland", "FLOOD"),
    ("Severe waterlogging reported across multiple wards", "FLOOD"),
    ("Flash floods triggered by cloudbursts in the hills", "FLOOD"),
    ("Rising water levels in the reservoir causing concern", "FLOOD"),

    # ── EARTHQUAKE ────────────────────────────────────
    ("Strong earthquake tremors felt across the entire city", "EARTHQUAKE"),
    ("Building collapsed after magnitude seven quake", "EARTHQUAKE"),
    ("Seismic activity detected along the fault line", "EARTHQUAKE"),
    ("Aftershocks continuing and residents advised to stay outdoors", "EARTHQUAKE"),
    ("Major earthquake measuring six on the Richter scale", "EARTHQUAKE"),
    ("Tectonic movement causing widespread structural damage", "EARTHQUAKE"),
    ("Ground shaking violently for over thirty seconds", "EARTHQUAKE"),
    ("Multiple buildings damaged by the earthquake", "EARTHQUAKE"),
    ("Tremor felt as far as two hundred kilometres away", "EARTHQUAKE"),
    ("Earthquake early warning system activated", "EARTHQUAKE"),
    ("Severe quake caused cracks in the highway bridge", "EARTHQUAKE"),
    ("Residents report violent shaking lasting a minute", "EARTHQUAKE"),
    ("Fault line rupture triggered the massive earthquake", "EARTHQUAKE"),
    ("Seismic sensors recording continuous aftershock activity", "EARTHQUAKE"),
    ("Earthquake damage assessment teams being deployed", "EARTHQUAKE"),
    ("Structures weakened by the initial quake now at risk", "EARTHQUAKE"),
    ("Magnitude eight earthquake devastates the coastal region", "EARTHQUAKE"),
    ("Ground liquefaction observed after the severe earthquake", "EARTHQUAKE"),
    ("Emergency shelters opened following the major earthquake", "EARTHQUAKE"),
    ("Historic buildings crumbled in the strong seismic event", "EARTHQUAKE"),
    ("People running out of buildings during earthquake tremors", "EARTHQUAKE"),
    ("Earthquake has disrupted water and power supply", "EARTHQUAKE"),
    ("Cracks appeared in the ground after the quake subsided", "EARTHQUAKE"),
    ("Rescue teams searching rubble after earthquake collapse", "EARTHQUAKE"),
    ("The earthquake caused a landslide blocking the road", "EARTHQUAKE"),
    ("Bridges inspected for structural damage after shaking", "EARTHQUAKE"),
    ("Seismograph showing ongoing tectonic instability", "EARTHQUAKE"),
    ("Strong foreshock raises fears of larger earthquake", "EARTHQUAKE"),

    # ── NONE ──────────────────────────────────────────
    ("Normal traffic conditions on all roads today", "NONE"),
    ("Weather forecast shows clear skies and mild temperatures", "NONE"),
    ("No incidents reported in the city this morning", "NONE"),
    ("All systems operating normally at the power plant", "NONE"),
    ("Routine inspection completed with no issues found", "NONE"),
    ("Community event scheduled at the town hall this weekend", "NONE"),
    ("New park opened for public use in the neighbourhood", "NONE"),
    ("School reopening after the holiday break", "NONE"),
    ("Construction of the new bridge is progressing on schedule", "NONE"),
    ("Local market busy with normal weekend shopping", "NONE"),
    ("Road maintenance work completed ahead of schedule", "NONE"),
    ("Air quality levels within acceptable range today", "NONE"),
    ("Regular safety drill conducted at the hospital", "NONE"),
    ("Public transport running on schedule this morning", "NONE"),
    ("Temperature is pleasant with no extreme weather expected", "NONE"),
    ("Library announced new opening hours for the summer", "NONE"),
    ("City council meeting discussed budget for next year", "NONE"),
    ("Sports event at the stadium went smoothly", "NONE"),
    ("Local festival preparations underway with no concerns", "NONE"),
    ("Electricity supply is stable across all districts", "NONE"),
    ("Happy to report nothing unusual happening today", "NONE"),
    ("Beautiful sunny day with children playing in the park", "NONE"),
    ("Annual tree planting drive held by volunteers", "NONE"),
    ("Tech conference happening at the convention centre", "NONE"),
    ("Grocery deliveries arriving on time as usual", "NONE"),
]

# ──── Model training ─────────────────────────────────────────────────────────
_model = None
_classes = []

def _train():
    global _model, _classes
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.naive_bayes import MultinomialNB
        from sklearn.pipeline import Pipeline

        texts = [t for t, _ in _CORPUS]
        labels = [l for _, l in _CORPUS]

        _model = Pipeline([
            ("tfidf", TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=800,
                stop_words="english",
                sublinear_tf=True,
            )),
            ("clf", MultinomialNB(alpha=0.05)),
        ])
        _model.fit(texts, labels)
        _classes = list(_model.classes_)
        log.info("Disaster classifier trained: %d samples, %d classes", len(texts), len(_classes))
    except ImportError:
        log.warning("scikit-learn not available — falling back to keyword classifier")
        _model = None

_train()


# ──── Keyword fallback ───────────────────────────────────────────────────────
_KEYWORDS = {
    "FIRE": ["fire", "blaze", "inferno", "flames", "wildfire", "burning",
             "smoke", "arson", "combustion", "firestorm"],
    "FLOOD": ["flood", "deluge", "inundation", "overflow", "waterlogging",
              "submerged", "rising water", "flash flood", "tsunami", "storm surge"],
    "EARTHQUAKE": ["earthquake", "quake", "tremor", "seismic", "aftershock",
                   "richter", "magnitude", "tectonic", "shaking", "fault line"],
}

def _keyword_classify(text: str) -> Dict:
    text_lower = text.lower()
    scores = {}
    for disaster, keywords in _KEYWORDS.items():
        hits = sum(1 for kw in keywords if kw in text_lower)
        if hits:
            scores[disaster] = hits
    if not scores:
        return {"type": "NONE", "confidence": 0.0, "method": "keyword"}
    best = max(scores, key=scores.get)
    confidence = round(min(scores[best] / len(_KEYWORDS[best]) + 0.3, 1.0), 2)
    return {"type": best, "confidence": confidence, "method": "keyword"}


# ──── Public API ─────────────────────────────────────────────────────────────
def classify(text: str) -> Dict:
    """
    Classify disaster text.

    Returns {"type": str, "confidence": float, "method": "ml"|"keyword"}.
    """
    if _model is not None:
        try:
            prediction = _model.predict([text])[0]
            probas = _model.predict_proba([text])[0]
            confidence = round(float(max(probas)), 2)
            return {
                "type": prediction,
                "confidence": confidence,
                "method": "ml",
            }
        except Exception:
            pass

    return _keyword_classify(text)
