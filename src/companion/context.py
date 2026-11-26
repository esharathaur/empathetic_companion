"""Conversational context tracker across turns."""

from __future__ import annotations

from dataclasses import dataclass, field

from .emotion import EmotionAssessment, analyze_emotion


@dataclass(frozen=True)
class ConversationContext:
    """Summarized context derived from conversation history and current turn."""

    turn_count: int
    dominant_emotion: str
    previous_emotion: str | None
    emotion_shift: str  # steady | escalating | easing | new
    recurring_themes: list[str] = field(default_factory=list)
    recent_user_snippets: list[str] = field(default_factory=list)
    last_coping_ids: list[str] = field(default_factory=list)
    last_follow_up_topic: str | None = None
    persistent_distress: bool = False


DISTRESS_EMOTIONS = {"sadness", "anxiety", "overwhelm", "loneliness", "anger", "guilt_shame"}


def build_context(history: list[dict], current_assessment: EmotionAssessment) -> ConversationContext:
    """Analyze prior turns to extract emotional continuity and recurring themes."""
    user_messages = [msg for msg in history if msg.get("role") == "user"]
    assistant_messages = [msg for msg in history if msg.get("role") == "assistant"]

    prior_emotions: list[str] = []
    theme_counts: dict[str, int] = {theme: 1 for theme in current_assessment.themes}

    for msg in user_messages[-6:]:
        meta = msg.get("metadata") or {}
        emotion = meta.get("emotion")
        themes = meta.get("themes")
        if not emotion:
            assessed = analyze_emotion(msg.get("content", ""))
            emotion = assessed.primary
            themes = assessed.themes
        prior_emotions.append(emotion)
        for theme in themes or []:
            theme_counts[theme] = theme_counts.get(theme, 0) + 1

    previous_emotion = prior_emotions[-1] if prior_emotions else None

    # Detect emotional trajectory across recent turns.
    if not previous_emotion:
        emotion_shift = "new"
    elif current_assessment.primary == "positive" and previous_emotion in DISTRESS_EMOTIONS:
        emotion_shift = "easing"
    elif current_assessment.intensity == "high" and previous_emotion in DISTRESS_EMOTIONS:
        emotion_shift = "escalating"
    else:
        emotion_shift = "steady"

    recurring_themes = [
        theme
        for theme, count in sorted(theme_counts.items(), key=lambda kv: kv[1], reverse=True)
        if count >= 2
    ] or list(current_assessment.themes)

    distress_turns = sum(1 for emo in prior_emotions[-4:] if emo in DISTRESS_EMOTIONS)
    if current_assessment.primary in DISTRESS_EMOTIONS:
        distress_turns += 1
    persistent_distress = distress_turns >= 3

    last_coping_ids: list[str] = []
    last_follow_up_topic: str | None = None
    for msg in assistant_messages[-3:]:
        meta = msg.get("metadata") or {}
        if meta.get("coping_id"):
            last_coping_ids.append(meta["coping_id"])
        if meta.get("follow_up_topic"):
            last_follow_up_topic = meta["follow_up_topic"]

    snippets = [msg.get("content", "").strip() for msg in user_messages[-3:] if msg.get("content")]

    return ConversationContext(
        turn_count=len(user_messages) + 1,
        dominant_emotion=current_assessment.primary,
        previous_emotion=previous_emotion,
        emotion_shift=emotion_shift,
        recurring_themes=recurring_themes,
        recent_user_snippets=snippets,
        last_coping_ids=last_coping_ids,
        last_follow_up_topic=last_follow_up_topic,
        persistent_distress=persistent_distress,
    )
