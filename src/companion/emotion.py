"""Emotion, intensity, and life-domain theme recognition."""

from __future__ import annotations

from dataclasses import dataclass, field
import re


@dataclass(frozen=True)
class EmotionAssessment:
    """Structured reading of emotional signals in a user message."""

    primary: str
    secondary: list[str] = field(default_factory=list)
    intensity: str = "moderate"  # low | moderate | high
    themes: list[str] = field(default_factory=list)
    needs_listening_space: bool = False
    scores: dict[str, float] = field(default_factory=dict)


EMOTION_LEXICON: dict[str, list[tuple[str, float]]] = {
    "sadness": [
        (r"\b(sad|sadness|down|heartbroken|grief|grieving|miserable|hopeless|empty|crying|cry|tears|depressed|blue|devastated)\b", 2.0),
        (r"\b(heavy heart|feel awful|feeling low|miss them|lost someone|broke down)\b", 2.2),
        (r"\b(disappointed|let down|hurt|aching)\b", 1.4),
    ],
    "anxiety": [
        (r"\b(anxious|anxiety|worried|worry|nervous|panicking|panic|scared|afraid|fearful|dread|uneasy|restless|spiraling)\b", 2.0),
        (r"\b(on edge|can't breathe|racing thoughts|heart racing|what if|terrified)\b", 2.3),
        (r"\b(tense|apprehensive|freaking out)\b", 1.6),
    ],
    "overwhelm": [
        (r"\b(overwhelmed|overwhelming|stressed|stress|burned out|burnout|exhausted|drained|swamped|drowning|too much)\b", 2.0),
        (r"\b(can't keep up|falling behind|breaking point|stretched thin|no energy|worn out)\b", 2.2),
        (r"\b(tired|fatigued|pressure|piling up)\b", 1.4),
    ],
    "loneliness": [
        (r"\b(lonely|loneliness|alone|isolated|isolation|abandoned|disconnected|invisible|left out)\b", 2.1),
        (r"\b(nobody understands|no one cares|no one to talk to|all by myself|nobody listens)\b", 2.4),
    ],
    "anger": [
        (r"\b(angry|anger|furious|mad|frustrated|frustrating|irritated|resentful|annoyed|betrayed|unfair)\b", 1.9),
        (r"\b(fed up|sick of|losing my patience|makes my blood boil|snapped)\b", 2.1),
    ],
    "guilt_shame": [
        (r"\b(guilty|guilt|ashamed|shame|embarrassed|worthless|failure|hate myself|regret|blame myself)\b", 2.1),
        (r"\b(my fault|not good enough|let everyone down|messed everything up)\b", 2.3),
    ],
    "confusion": [
        (r"\b(confused|uncertain|lost|stuck|torn|indecisive|unsure|directionless)\b", 1.7),
        (r"\b(don't know what to do|can't decide|no idea what next|mixed feelings)\b", 2.0),
    ],
    "positive": [
        (r"\b(better|relieved|relief|grateful|thankful|hopeful|calm|peaceful|happy|proud|excited|encouraged)\b", 1.8),
        (r"\b(good day|feeling okay|makes sense|helped a lot|manageable)\b", 1.7),
    ],
}

NEGATED_POSITIVE_RE = re.compile(
    r"\b(not|never|hardly|barely|don't feel|do not feel|isn't|aren't)\s+(okay|fine|good|better|happy|calm|hopeful|well)\b",
    re.IGNORECASE,
)

HIGH_INTENSITY_RE = re.compile(
    r"\b(extremely|completely|totally|so much|unbearable|can't handle|cannot handle|deeply|terribly|constantly|every single day|falling apart|breaking down)\b",
    re.IGNORECASE,
)
LOW_INTENSITY_RE = re.compile(
    r"\b(a bit|a little|slightly|somewhat|kind of|sort of|mildly)\b",
    re.IGNORECASE,
)

THEME_PATTERNS: dict[str, re.Pattern[str]] = {
    "work_study": re.compile(r"\b(work|job|boss|coworker|career|deadline|office|meeting|school|exam|college|university|assignment|grades|layoff)\b", re.IGNORECASE),
    "relationships": re.compile(r"\b(partner|husband|wife|boyfriend|girlfriend|friend|friends|family|mom|dad|parent|parents|breakup|argument|fight|divorce|relationship)\b", re.IGNORECASE),
    "sleep_health": re.compile(r"\b(sleep|insomnia|nightmare|awake|tired|exhausted|headache|appetite|sick|pain|health|doctor)\b", re.IGNORECASE),
    "loss_change": re.compile(r"\b(loss|lost|died|passed away|funeral|grief|moving|moved|transition|change|ended)\b", re.IGNORECASE),
    "self_worth": re.compile(r"\b(worthless|failure|not enough|imposter|confidence|insecure|myself|hate myself)\b", re.IGNORECASE),
}

VENTING_CUE_RE = re.compile(
    r"\b(just needed to vent|just want to talk|need someone to listen|don't want advice|just listening)\b",
    re.IGNORECASE,
)


def analyze_emotion(text: str) -> EmotionAssessment:
    """Detect primary/secondary emotions, intensity, and conversational themes."""
    cleaned = text.strip()
    lowered = cleaned.lower()
    scores: dict[str, float] = {emotion: 0.0 for emotion in EMOTION_LEXICON}

    for emotion, patterns in EMOTION_LEXICON.items():
        for pattern, weight in patterns:
            matches = re.findall(pattern, lowered)
            if matches:
                scores[emotion] += weight * len(matches)

    if NEGATED_POSITIVE_RE.search(lowered):
        scores["positive"] = max(0.0, scores["positive"] - 2.5)
        scores["sadness"] += 1.5
        scores["overwhelm"] += 0.8

    ranked = sorted(
        ((emotion, score) for emotion, score in scores.items() if score > 0.0),
        key=lambda item: item[1],
        reverse=True,
    )

    if not ranked:
        primary = "neutral"
        secondary: list[str] = []
    else:
        primary = ranked[0][0]
        secondary = [emotion for emotion, score in ranked[1:3] if score >= 1.2]

    # Determine emotional intensity.
    top_score = ranked[0][1] if ranked else 0.0
    if HIGH_INTENSITY_RE.search(lowered) or top_score >= 4.0 or cleaned.count("!") >= 2:
        intensity = "high"
    elif LOW_INTENSITY_RE.search(lowered) and top_score < 3.0:
        intensity = "low"
    elif top_score > 0.0:
        intensity = "moderate"
    else:
        intensity = "low"

    themes = [name for name, pat in THEME_PATTERNS.items() if pat.search(lowered)]
    needs_listening_space = bool(VENTING_CUE_RE.search(lowered))

    return EmotionAssessment(
        primary=primary,
        secondary=secondary,
        intensity=intensity,
        themes=themes,
        needs_listening_space=needs_listening_space,
        scores={k: round(v, 2) for k, v in scores.items() if v > 0.0},
    )
