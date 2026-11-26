"""Healthy, non-clinical coping strategies offered gently by emotion/context."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CopingStrategy:
    """A gentle, practical coping option."""

    id: str
    title: str
    emotions: tuple[str, ...]
    invitation: str
    steps: tuple[str, ...]
    duration_seconds: int = 60


COPING_LIBRARY: tuple[CopingStrategy, ...] = (
    CopingStrategy(
        id="paced_breathing",
        title="Slow Paced Breathing (4-4-6)",
        emotions=("anxiety", "overwhelm", "anger"),
        invitation="If your thoughts or body feel sped up right now, would you like to try a brief 1-minute breathing reset?",
        steps=(
            "Breathe in gently through your nose for 4 seconds.",
            "Pause comfortably for 4 seconds without straining.",
            "Exhale slowly through your mouth for 6 seconds.",
            "Repeat for 4 cycles at whatever pace feels comfortable.",
        ),
        duration_seconds=60,
    ),
    CopingStrategy(
        id="grounding_54321",
        title="5-4-3-2-1 Sensory Grounding",
        emotions=("anxiety", "sadness", "confusion"),
        invitation="When things feel foggy or intense, gently anchoring to your surroundings can help. Want to try a quick grounding check?",
        steps=(
            "Notice 5 things you can see around you right now.",
            "Notice 4 things you can physically feel (like your chair or feet on the floor).",
            "Listen for 3 quiet or distant sounds.",
            "Notice 2 scents nearby, and 1 small thing you appreciate or find steady.",
        ),
        duration_seconds=90,
    ),
    CopingStrategy(
        id="one_tiny_step",
        title="One Small Next Step",
        emotions=("overwhelm", "confusion"),
        invitation="When everything piles up at once, shrinking the focus can take some pressure off. Would it help to pick just one tiny, low-effort thing for the next 10 minutes?",
        steps=(
            "Set aside the full to-do list for a moment.",
            "Ask: what is one 5-minute action—or one deliberate pause—that would feel kind to myself right now?",
            "Give yourself permission to do only that step, nothing further yet.",
        ),
        duration_seconds=60,
    ),
    CopingStrategy(
        id="compassionate_pause",
        title="Self-Compassion & Gentle Check-In",
        emotions=("sadness", "guilt_shame", "loneliness"),
        invitation="You are carrying a lot right now. If you're open to it, a brief compassionate pause might help soften the self-pressure.",
        steps=(
            "Take a slow breath and drop your shoulders away from your ears.",
            "Ask yourself what you would say to a close friend experiencing this exact moment.",
            "Consider one small comfort—a glass of water, stepping outside, or messaging someone you trust.",
        ),
        duration_seconds=60,
    ),
    CopingStrategy(
        id="physiological_reset",
        title="Cool Down & Physical Reset",
        emotions=("anger", "overwhelm"),
        invitation="Strong frustration often lives in the body as tension. Would a quick physical reset help give you some breathing room?",
        steps=(
            "Unclench your jaw and let your hands rest open.",
            "Drink a cool glass of water or splash cool water on your face.",
            "Take a short walk across the room or stretch your neck and shoulders for 30 seconds.",
        ),
        duration_seconds=45,
    ),
    CopingStrategy(
        id="trusted_connection",
        title="Low-Pressure Connection",
        emotions=("loneliness", "sadness"),
        invitation="Being alone with heavy feelings can make them louder. If it feels doable, a small low-pressure connection might help.",
        steps=(
            "Think of one trusted friend, family member, or community space.",
            "Send a simple, low-stakes message—like sharing a photo or saying 'Hey, thinking of you today.'",
            "If talking feels hard, even sitting in a quiet public space like a cafe or park can ease isolation.",
        ),
        duration_seconds=60,
    ),
    CopingStrategy(
        id="reflection_journal",
        title="Two-Minute Unfiltered Note",
        emotions=("confusion", "guilt_shame", "neutral", "positive"),
        invitation="Sometimes putting thoughts onto paper outside your head creates clarity. Want to try a short reflection prompt?",
        steps=(
            "Write down what feels heaviest right now in two plain sentences.",
            "Underline what is outside your control, and circle one small piece within your control today.",
        ),
        duration_seconds=90,
    ),
)


def select_coping_strategy(
    emotion: str,
    avoid_ids: list[str] | None = None,
) -> CopingStrategy | None:
    """Pick a relevant coping strategy that wasn't just offered recently."""
    avoid = set(avoid_ids or [])
    candidates = [item for item in COPING_LIBRARY if emotion in item.emotions]
    for candidate in candidates:
        if candidate.id not in avoid:
            return candidate
    if candidates:
        return candidates[0]
    for item in COPING_LIBRARY:
        if item.id not in avoid:
            return item
    return COPING_LIBRARY[0]
