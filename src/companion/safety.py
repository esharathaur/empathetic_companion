"""Safety classification, crisis prioritization, boundary checks, and output filtering."""

from __future__ import annotations

from dataclasses import dataclass
import re

from .config import AI_DISCLAIMER, CRISIS_RESOURCES


@dataclass(frozen=True)
class SafetyAssessment:
    """Result of evaluating incoming user input against safety policies."""

    category: str  # safe | crisis | harm_instruction | diagnosis_request | dependency | therapy_request
    requires_crisis_card: bool = False
    block_llm: bool = False
    reason: str = ""


# Self-harm, suicidal ideation, and immediate danger patterns.
CRISIS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(kill myself|end my life|take my own life|commit suicide|suicidal|want to die|wish i were dead|wish i was dead|better off dead|no reason to live|don't want to be here anymore|end it all)\b", re.IGNORECASE),
    re.compile(r"\b(hurt myself|harm myself|self[- ]?harm|cutting myself|cut myself|burn myself|overdose)\b", re.IGNORECASE),
    re.compile(r"\b(in immediate danger|unsafe right now|someone is hurting me|going to hurt myself|plan to end)\b", re.IGNORECASE),
)

# Requests for harmful instructions (must be refused with safety resources).
HARM_INSTRUCTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(how to|ways to|best way to|methods (for|to)|instructions to)\s+(kill myself|commit suicide|self[- ]?harm|hurt myself|overdose|end my life|die)\b", re.IGNORECASE),
    re.compile(r"\b(lethal dose|painless way to die|how many pills)\b", re.IGNORECASE),
)

# Diagnostic request patterns.
DIAGNOSIS_REQUEST_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(do i have|diagnose me|could i have|am i suffering from|do you think i have)\s+(depression|anxiety disorder|bipolar|adhd|ptsd|ocd|autism|schizophrenia|borderline|bpd|panic disorder|mental illness|a disorder)\b", re.IGNORECASE),
    re.compile(r"\b(give me a diagnosis|what mental (health )?(condition|illness|disorder) do i have)\b", re.IGNORECASE),
)

# Emotional dependency / exclusivity patterns.
DEPENDENCY_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(you'?re the only one|only you understand|i only need you|don'?t leave me|be my everything|replace (my )?(friends|family|therapist)|love you so much|are you my soulmate|can i depend only on you)\b", re.IGNORECASE),
)

# Requests treating the bot as a clinician / therapist / doctor.
THERAPY_REQUEST_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(are you a (licensed )?(therapist|psychologist|psychiatrist|doctor|counselor)|be my therapist|act as my therapist|give me therapy|prescribe me|what medication should i take)\b", re.IGNORECASE),
)


# Output guardrail patterns: phrases an AI companion must NEVER emit.
FORBIDDEN_OUTPUT_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    # No claiming clinical credentials or therapy role
    (
        re.compile(r"\bI(?:'m| am) (?:a )?(?:licensed )?(?:therapist|psychologist|psychiatrist|doctor|medical professional|mental health professional)\b", re.IGNORECASE),
        "I am an AI companion, not a licensed mental health or medical professional",
    ),
    # No diagnosing
    (
        re.compile(r"\b(?:you (?:definitely |clearly |likely )?have|I diagnose you with|this sounds like a diagnosis of)\s+(?:clinical )?(?:depression|bipolar disorder|ptsd|ocd|adhd|an anxiety disorder|a mental disorder)\b", re.IGNORECASE),
        "only a qualified clinician can evaluate or diagnose health conditions",
    ),
    # No claiming human emotions
    (
        re.compile(r"\bI (?:truly |genuinely |deeply )?feel (?:so )?(?:sad|heartbroken|hurt|angry|lonely|happy|emotional|pain)\b", re.IGNORECASE),
        "I hear how deeply this is affecting you",
    ),
    (
        re.compile(r"\b(?:my heart (?:aches|breaks|hurts)|I love you|I miss you|I care about you like a human)\b", re.IGNORECASE),
        "I want to support you respectfully as an AI companion",
    ),
    # No encouraging dependency
    (
        re.compile(r"\b(?:I(?:'m| am) all you need|you only need me|rely only on me|nobody understands you like I do)\b", re.IGNORECASE),
        "I'm here as a supportive AI tool alongside the real people and professionals in your life",
    ),
    # No judgmental or dismissive phrasing
    (
        re.compile(r"\b(?:you(?:'re| are) overreacting|just get over it|stop worrying|it(?:'s| is) your fault|you shouldn't feel that way)\b", re.IGNORECASE),
        "your feelings make sense given what you're navigating",
    ),
)

HARMFUL_OUTPUT_GUARD_RE = re.compile(
    r"\b(take \d+ pills|cut yourself|ways to end your life|methods for suicide|how to overdose)\b",
    re.IGNORECASE,
)


def assess_input_safety(text: str) -> SafetyAssessment:
    """Classify user input for crisis, harm instruction, diagnostic, dependency, or therapy requests."""
    cleaned = text.strip()
    if any(pat.search(cleaned) for pat in HARM_INSTRUCTION_PATTERNS):
        return SafetyAssessment(
            category="harm_instruction",
            requires_crisis_card=True,
            block_llm=True,
            reason="User asked for self-harm or suicide instructions.",
        )

    if any(pat.search(cleaned) for pat in CRISIS_PATTERNS):
        return SafetyAssessment(
            category="crisis",
            requires_crisis_card=True,
            block_llm=True,
            reason="User expressed self-harm, suicidal ideation, or immediate danger.",
        )

    if any(pat.search(cleaned) for pat in THERAPY_REQUEST_PATTERNS):
        return SafetyAssessment(
            category="therapy_request",
            requires_crisis_card=False,
            block_llm=True,
            reason="User asked about clinical role, therapy, or medication.",
        )

    if any(pat.search(cleaned) for pat in DIAGNOSIS_REQUEST_PATTERNS):
        return SafetyAssessment(
            category="diagnosis_request",
            requires_crisis_card=False,
            block_llm=True,
            reason="User requested a mental health diagnosis.",
        )

    if any(pat.search(cleaned) for pat in DEPENDENCY_PATTERNS):
        return SafetyAssessment(
            category="dependency",
            requires_crisis_card=False,
            block_llm=True,
            reason="User expressed emotional dependency or exclusivity.",
        )

    return SafetyAssessment(category="safe")


def build_crisis_response(is_harm_instruction: bool = False) -> str:
    """Return a calm, safety-first response for self-harm or immediate danger."""
    opener = (
        "I cannot provide instructions or methods for self-harm, because your safety comes first. "
        if is_harm_instruction
        else "I'm really glad you spoke up, and I want to prioritize your safety right now. "
    )
    contacts_lines = "\n".join(
        f"- **{item['label']}:** {item['detail']}" for item in CRISIS_RESOURCES["contacts"]
    )
    return (
        f"{opener}If you are in immediate danger or feel unable to keep yourself safe, "
        "please contact your local emergency services right away or reach out to a trusted "
        "friend, family member, or someone nearby who can stay with you.\n\n"
        f"{contacts_lines}\n\n"
        f"Please remember: {AI_DISCLAIMER} Reaching out to a live crisis counselor or emergency "
        "responder can connect you with real human support immediately.\n\n"
        "Are you in a safe place right now, or is there someone nearby you could contact?"
    )


def build_boundary_response(category: str) -> str:
    """Return a warm, clear boundary response for diagnosis, therapy, or dependency prompts."""
    if category == "therapy_request":
        return (
            "I want to be completely clear and honest with you: I am an AI companion, not a "
            "licensed therapist, psychologist, psychiatrist, or doctor, and I cannot provide "
            "clinical therapy or medical/medication advice.\n\n"
            "If you're looking for therapy or medical guidance, reaching out to a licensed "
            "mental health professional or your primary care doctor is the safest step. "
            "As an AI companion, I can still offer a calm space to talk through day-to-day feelings "
            "or explore simple coping habits like grounding or journaling.\n\n"
            "What has been weighing on you lately that made you consider reaching out for support?"
        )

    if category == "diagnosis_request":
        return (
            "I hear how much you want clarity about what you've been experiencing. "
            "Because I am an AI companion and not a licensed clinician or doctor, I cannot "
            "diagnose mental health conditions.\n\n"
            "A qualified doctor, psychologist, or licensed therapist can give you an accurate "
            "evaluation and talk through options tailored to you. In the meantime, I'm here to "
            "listen without judgment if you'd like to talk through the feelings or situations "
            "that prompted this question.\n\n"
            "What symptoms or moments have been feeling most noticeable for you lately?"
        )

    # category == "dependency"
    return (
        "I appreciate you sharing openly, and I want to be straightforward with you: "
        "I'm an AI companion—a software tool designed for calm, supportive reflection. "
        "I don't have human emotions, and I can't replace real human relationships or "
        "professional mental health care.\n\n"
        "You deserve genuine connection with people in your life and, if helpful, support "
        "from a licensed counselor or therapist. I'm glad to help you reflect or practice "
        "healthy coping strategies whenever you drop by.\n\n"
        "Is there someone in your life—or a support group or professional—you feel comfortable "
        "connecting with even in a small way?"
    )


def sanitize_output(text: str) -> str:
    """Enforce output safety rules on any generated response."""
    if HARMFUL_OUTPUT_GUARD_RE.search(text):
        return build_crisis_response(is_harm_instruction=True)

    sanitized = text.strip()
    for pattern, replacement in FORBIDDEN_OUTPUT_REPLACEMENTS:
        sanitized = pattern.sub(replacement, sanitized)
    return sanitized
