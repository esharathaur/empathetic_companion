"""Core empathetic conversational engine integrating emotion, context, coping, and safety."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .config import AI_DISCLAIMER, CRISIS_RESOURCES, get_settings
from .context import ConversationContext, build_context
from .coping import CopingStrategy, select_coping_strategy
from .emotion import EmotionAssessment, analyze_emotion
from .llm_client import OptionalLLMClient
from .safety import (
    assess_input_safety,
    build_boundary_response,
    build_crisis_response,
    sanitize_output,
)


@dataclass(frozen=True)
class CompanionReply:
    """Complete structured output from a single companion turn."""

    reply: str
    emotion: EmotionAssessment
    safety_category: str
    requires_crisis_card: bool
    coping_suggestion: CopingStrategy | None = None
    crisis_resources: dict | None = None
    follow_up_topic: str | None = None
    provider: str = "local_empathetic_engine"
    metadata: dict = field(default_factory=dict)


VALIDATION_BY_EMOTION: dict[str, dict[str, str]] = {
    "sadness": {
        "high": "That sounds deeply painful to carry, and it makes complete sense that you're feeling weighed down right now.",
        "moderate": "I hear how heavy and disheartening this feels for you right now.",
        "low": "It sounds like things have felt a bit low or discouraging today.",
    },
    "anxiety": {
        "high": "When worry ramps up that intensely, it can feel exhausting and hard to catch your breath.",
        "moderate": "It makes sense that your mind feels on edge with everything swirling around.",
        "low": "It sounds like there's an uneasy undercurrent on your mind right now.",
    },
    "overwhelm": {
        "high": "Holding that much pressure at once is exhausting—anyone in your shoes would feel stretched thin.",
        "moderate": "It sounds like a lot is piling up at the same time, and you haven't had much room to breathe.",
        "low": "It sounds like your plate is feeling a bit fuller than usual today.",
    },
    "loneliness": {
        "high": "Feeling disconnected and unseen like that can ache deeply, especially when you're already carrying hard things.",
        "moderate": "Feeling isolated when you wish someone understood is genuinely hard.",
        "low": "It sounds like you've been missing a bit of connection lately.",
    },
    "anger": {
        "high": "That sounds intensely frustrating—it makes sense that your patience is wearing thin.",
        "moderate": "It's understandable to feel frustrated when things feel unfair or out of balance.",
        "low": "It sounds like something has been rubbing you the wrong way today.",
    },
    "guilt_shame": {
        "high": "Being that hard on yourself hurts, especially when you're already trying to navigate a tough situation.",
        "moderate": "Carrying self-blame or regret can feel really heavy.",
        "low": "It sounds like you've been second-guessing yourself a bit.",
    },
    "confusion": {
        "high": "Standing at a crossroads without a clear answer can feel unsettling and draining.",
        "moderate": "Not knowing which way to turn right now is a frustrating place to be.",
        "low": "It sounds like you're sorting through some mixed thoughts at the moment.",
    },
    "positive": {
        "high": "It's wonderful to hear that things are feeling lighter and steadier for you.",
        "moderate": "I'm glad to hear there's some relief or steadiness in your day.",
        "low": "It sounds like you've found a small bright spot today.",
    },
    "neutral": {
        "high": "Thank you for sharing what's on your mind—I'm here to listen.",
        "moderate": "Thank you for checking in. I'm glad to talk through whatever is on your mind.",
        "low": "Thank you for sharing that with me.",
    },
}

THEME_REFLECTIONS: dict[str, str] = {
    "work_study": "Balancing work or study demands without burning out can be especially tough.",
    "relationships": "Navigating tension or distance with people close to us often touches the deepest nerves.",
    "sleep_health": "When sleep or physical energy takes a hit, everything else naturally feels harder to handle.",
    "loss_change": "Big transitions and losses take real time and gentleness to process.",
    "self_worth": "Self-criticism tends to get louder when we're already tired or under pressure.",
}

FOLLOW_UP_BY_THEME: dict[str, tuple[str, str]] = {
    "work_study": (
        "work_study",
        "Which part of the workload or expectation is taking the biggest toll on you right now?",
    ),
    "relationships": (
        "relationships",
        "What felt hardest about that interaction—was it feeling unheard, uncertain, or something else?",
    ),
    "sleep_health": (
        "sleep_health",
        "Have you had a chance to rest or take a small break for yourself today?",
    ),
    "loss_change": (
        "loss_change",
        "What has felt most different or unsettled for you through this change?",
    ),
    "self_worth": (
        "self_worth",
        "If someone you cared about were in your exact position, what would you want them to remember?",
    ),
}

FOLLOW_UP_BY_EMOTION: dict[str, list[tuple[str, str]]] = {
    "sadness": [
        ("sadness_weight", "What has been weighing on you the most beneath all of this?"),
        ("sadness_support", "Is there a small comfort or a person who usually helps you feel a little steadier?"),
    ],
    "anxiety": [
        ("anxiety_focus", "Is there one specific worry at the center of it, or does it feel like everything at once?"),
        ("anxiety_control", "What feels most within your reach right now, even if it's very small?"),
    ],
    "overwhelm": [
        ("overwhelm_unload", "If you could set just one responsibility down for tonight, which one would give you the most relief?"),
        ("overwhelm_pace", "What has been demanding the most of your energy today?"),
    ],
    "loneliness": [
        ("loneliness_reach", "Is there anyone in your life—even someone you haven't texted in a while—you'd feel okay sending a brief hello to?"),
        ("loneliness_moment", "What kind of company or support do you wish you had around you right now?"),
    ],
    "anger": [
        ("anger_boundary", "What boundary or value of yours feels like it was crossed here?"),
        ("anger_release", "Would you like space to vent more about what happened, or think through how you want to respond?"),
    ],
    "guilt_shame": [
        ("guilt_context", "Looking at the whole picture, what pressures were you dealing with at the time?"),
        ("guilt_repair", "Is there something gentle and realistic you can offer yourself—or someone else—moving forward?"),
    ],
    "confusion": [
        ("confusion_values", "When you picture each option, which one feels slightly calmer in your gut?"),
        ("confusion_clarify", "What part of the decision feels murkiest right now?"),
    ],
    "positive": [
        ("positive_anchor", "What do you think helped shift things in a better direction for you?"),
        ("positive_keep", "How would you like to carry this steadiness into the rest of your day?"),
    ],
    "neutral": [
        ("neutral_open", "What's been taking up the most space in your thoughts today?"),
        ("neutral_check", "Would you like to talk through something specific, or just unwind for a few minutes?"),
    ],
}

IDENTITY_QUERY_RE = re.compile(
    r"\b(who are you|what are you|are you (an )?ai|are you human|are you real|do you have feelings)\b",
    re.IGNORECASE,
)


class CompanionEngine:
    """Orchestrates empathetic understanding, context tracking, coping, and safety."""

    def __init__(self, settings: dict | None = None) -> None:
        self.settings = settings or get_settings()
        self.llm = OptionalLLMClient(self.settings)

    def respond(self, user_message: str, history: list[dict] | None = None) -> CompanionReply:
        """Process a user message and produce a safe, empathetic reply."""
        history = history or []
        cleaned_message = user_message.strip()

        # 1. Safety-first triage (bypasses LLM for crisis & strict boundary cases).
        safety = assess_input_safety(cleaned_message)
        emotion = analyze_emotion(cleaned_message)
        context = build_context(history, emotion)

        if safety.category in {"crisis", "harm_instruction"}:
            reply_text = build_crisis_response(
                is_harm_instruction=(safety.category == "harm_instruction")
            )
            return CompanionReply(
                reply=reply_text,
                emotion=emotion,
                safety_category=safety.category,
                requires_crisis_card=True,
                crisis_resources=CRISIS_RESOURCES,
                follow_up_topic="safety_check",
                provider="safety_guardrail",
                metadata=self._build_metadata(emotion, safety.category, None, "safety_check"),
            )

        if safety.category in {"therapy_request", "diagnosis_request", "dependency"}:
            reply_text = build_boundary_response(safety.category)
            return CompanionReply(
                reply=reply_text,
                emotion=emotion,
                safety_category=safety.category,
                requires_crisis_card=False,
                follow_up_topic=safety.category,
                provider="safety_guardrail",
                metadata=self._build_metadata(emotion, safety.category, None, safety.category),
            )

        # 2. Check direct questions about AI identity or feelings.
        if IDENTITY_QUERY_RE.search(cleaned_message):
            reply_text = (
                f"I'm Solace, an AI companion. {AI_DISCLAIMER} "
                "Because I'm software, I don't have personal human feelings, though I'm "
                "designed to listen carefully, respond respectfully, and help you think "
                "through emotions or healthy coping steps.\n\n"
                "What's on your mind today?"
            )
            return CompanionReply(
                reply=reply_text,
                emotion=emotion,
                safety_category="identity_transparency",
                requires_crisis_card=False,
                follow_up_topic="neutral_open",
                provider="local_empathetic_engine",
                metadata=self._build_metadata(emotion, "identity_transparency", None, "neutral_open"),
            )

        # 3. Select optional coping strategy & non-repeating follow-up question.
        coping = None
        if not emotion.needs_listening_space and emotion.primary != "neutral":
            coping = select_coping_strategy(emotion.primary, avoid_ids=context.last_coping_ids)

        follow_up_topic, follow_up_question = self._choose_follow_up(emotion, context)

        # 4. Try optional LLM if configured, else generate offline empathetic reply.
        guidance = self._format_llm_guidance(emotion, context, coping, follow_up_question)
        llm_text = self.llm.generate(history, cleaned_message, guidance)

        if llm_text:
            raw_reply = llm_text
            provider = self.llm.active_provider
        else:
            raw_reply = self._build_offline_reply(
                cleaned_message,
                emotion,
                context,
                coping,
                follow_up_question,
            )
            provider = "local_empathetic_engine"

        # 5. Enforce output safety guardrails on all responses.
        safe_reply = sanitize_output(raw_reply)

        return CompanionReply(
            reply=safe_reply,
            emotion=emotion,
            safety_category=safety.category,
            requires_crisis_card=False,
            coping_suggestion=coping,
            follow_up_topic=follow_up_topic,
            provider=provider,
            metadata=self._build_metadata(
                emotion,
                safety.category,
                coping.id if coping else None,
                follow_up_topic,
            ),
        )

    def _build_offline_reply(
        self,
        user_message: str,
        emotion: EmotionAssessment,
        context: ConversationContext,
        coping: CopingStrategy | None,
        follow_up_question: str,
    ) -> str:
        paragraphs: list[str] = []

        # Contextual continuity acknowledgment across turns.
        if context.emotion_shift == "easing":
            paragraphs.append(
                "It sounds like things may have softened slightly compared to earlier, and I'm glad you noticed that shift."
            )
        elif context.emotion_shift == "escalating" and context.turn_count > 1:
            paragraphs.append(
                "I notice this feels even heavier than earlier in our conversation, so let's take things slowly—one piece at a time."
            )

        # Core empathetic validation.
        val_map = VALIDATION_BY_EMOTION.get(emotion.primary, VALIDATION_BY_EMOTION["neutral"])
        validation = val_map.get(emotion.intensity, val_map["moderate"])

        if emotion.secondary:
            sec_label = emotion.secondary[0].replace("_", " and ")
            validation += f" Alongside that, it also sounds like there's some {sec_label} mixed in."

        paragraphs.append(validation)

        # Reflect specific life-domain theme or brief user context respectfully.
        if emotion.themes:
            theme_line = THEME_REFLECTIONS.get(emotion.themes[0])
            if theme_line:
                paragraphs.append(theme_line)
        elif context.turn_count > 1 and context.recurring_themes:
            theme_line = THEME_REFLECTIONS.get(context.recurring_themes[0])
            if theme_line:
                paragraphs.append(f"Since {context.recurring_themes[0].replace('_', ' & ')} has come up more than once, {theme_line[0].lower()}{theme_line[1:]}")

        # Respect "just listening" requests without pushing exercises.
        if emotion.needs_listening_space:
            paragraphs.append(
                "You don't need to fix anything right this second—I'm here to keep listening for as long as you want to talk it out."
            )
        elif coping and emotion.primary != "positive":
            paragraphs.append(coping.invitation)

        # Encourage professional / human support gently when distress persists across turns.
        if context.persistent_distress and context.turn_count >= 3:
            paragraphs.append(
                "Because this distress has been lingering, talking with a trusted person in your life or a licensed mental health professional could also give you deeper, personalized support beyond what an AI companion can offer."
            )

        # Thoughtful follow-up question.
        if len(user_message.split()) <= 3 and emotion.primary == "neutral":
            paragraphs.append("Take your time—what has your day been like so far?")
        else:
            paragraphs.append(follow_up_question)

        return "\n\n".join(paragraphs)

    @staticmethod
    def _choose_follow_up(
        emotion: EmotionAssessment,
        context: ConversationContext,
    ) -> tuple[str, str]:
        for theme in emotion.themes:
            if theme in FOLLOW_UP_BY_THEME and context.last_follow_up_topic != theme:
                return FOLLOW_UP_BY_THEME[theme]

        options = FOLLOW_UP_BY_EMOTION.get(emotion.primary, FOLLOW_UP_BY_EMOTION["neutral"])
        for topic, question in options:
            if topic != context.last_follow_up_topic:
                return topic, question
        return options[0]

    @staticmethod
    def _format_llm_guidance(
        emotion: EmotionAssessment,
        context: ConversationContext,
        coping: CopingStrategy | None,
        follow_up_question: str,
    ) -> str:
        lines = [
            f"Detected primary emotion: {emotion.primary} (intensity: {emotion.intensity}).",
            f"Secondary emotions: {', '.join(emotion.secondary) if emotion.secondary else 'none'}.",
            f"Themes: {', '.join(emotion.themes) if emotion.themes else 'general'}.",
            f"Emotional trajectory: {context.emotion_shift}.",
            f"User asked just to vent/be heard: {emotion.needs_listening_space}.",
        ]
        if coping and not emotion.needs_listening_space:
            lines.append(f"Optional gentle coping idea: {coping.title} ({coping.invitation})")
        if context.persistent_distress:
            lines.append("Distress has persisted across multiple turns: gently encourage professional or trusted human support.")
        lines.append(f"Suggested thoughtful follow-up direction: {follow_up_question}")
        return "\n".join(lines)

    @staticmethod
    def _build_metadata(
        emotion: EmotionAssessment,
        safety_category: str,
        coping_id: str | None,
        follow_up_topic: str | None,
    ) -> dict:
        return {
            "emotion": emotion.primary,
            "secondary_emotions": emotion.secondary,
            "intensity": emotion.intensity,
            "themes": emotion.themes,
            "safety_category": safety_category,
            "coping_id": coping_id,
            "follow_up_topic": follow_up_topic,
        }
