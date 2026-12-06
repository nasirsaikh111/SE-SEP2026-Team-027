"""Ask Sangam guardrails: refusal and domain checks that run before the Gemini call."""
import json
import re

from .text import tokens

# Requests the assistant must refuse: only IIC can approve or pair
APPROVAL_RE = re.compile(r'\b(approve|assign|pair|verify|make me|match me)\b', re.I)
SELF_RE = re.compile(r'\b(me|my|mine|this|now|immediately|please|just|any)\b', re.I)
HOW_RE = re.compile(r'^\s*(how|who|what|when|why|does|do|can|is|are|which)\b', re.I)


# 'Approve my request' is refused, 'How does IIC approve?' is answered
def is_decision_request(message):
    """True for 'approve my request' / 'assign me a mentor' style asks the assistant must refuse."""
    m = message or ''
    return bool(APPROVAL_RE.search(m) and SELF_RE.search(m) and not HOW_RE.search(m))


# ------------------------------------------------------------------ domain guardrail
# Words that show a question is about using Sangam (stemmed the same way as tokens())
SANGAM_TERMS = set(tokens('''sangam mentor mentee mentorship mentoring request requests meeting meetings session sessions goal goals
milestone feedback rating iic admin administrator profile register registration signup login sign password account approve approval
approved pending verify verified verification alumni availability available capacity pathway venture higher studies job internship
outcome outcomes admission offer notification notifications email emails alert alerts inactivity summary summaries note notes
priority suggestion suggestions suggested match matched matching pair pairs insights dashboard export csv privacy data stored store
chat message messages ai assistant withdraw withdrawal close closed closing change student students mentors degree level eligible
fortnightly reminder reminders'''))
# Clear signs of an unrelated request, blocked even if a Sangam word also appears
OFF_TOPIC_TERMS = set(tokens('''weather temperature joke jokes poem song lyrics cricket football ipl stock stocks price bitcoin
crypto movie movies film recipe cook translate translation integral equation homework assignment essay debug laptop
buy shopping capital country president election politics news horoscope game games travel flight hotel'''))
# Ambiguous words that are not enough on their own to make a question about Sangam
WEAK_TERMS = set(tokens('match data change level close store message chat available job offer note email'))


def is_out_of_domain(message):
    """True when a question is not about the Sangam app, so the assistant should decline."""
    words = set(tokens(message))
    if words & OFF_TOPIC_TERMS:
        return True
    strong = (words & SANGAM_TERMS) - WEAK_TERMS
    return not strong


# ------------------------------------------------------------------ Gemini prompt for Ask Sangam
OOS_TOKEN = 'OUT_OF_SCOPE'


# The knowledge bank is small, so every published article goes into the prompt
def system_prompt(articles):
    """articles: list of dicts with id/title/content."""
    context = '\n'.join(f"[{a['id']}] {a['title']}: {a['content'][:1200]}" for a in articles)
    return ('You are the Sangam helpdesk for the IITM BS Degree mentoring platform. Answer ONLY questions about using the Sangam app, '
            'and only from the approved knowledge below. If the question is not about Sangam, or the knowledge does not cover it, '
            f'reply with exactly {OOS_TOKEN} and nothing else. '
            'Never claim to approve mentors, students, or matches; refuse such requests and point to IIC. Do not invent policy. '
            'Do not give general career, coding or study advice. Do not ask for passwords or personal IDs. Keep answers concise. '
            'Reply as JSON: {"answer": "<text>", "sources": [<ids of the articles you used>]}.'
            '\nApproved knowledge:\n' + context)


# Gemini replies with JSON; fall back to the raw text when it is not valid JSON
def parse_reply(text):
    """Returns (answer, source_ids)."""
    t = (text or '').strip()
    if t.startswith('```'):
        t = t.strip('`').split('\n', 1)[-1].rsplit('```', 1)[0]
    try:
        d = json.loads(t)
        return str(d.get('answer', '')).strip(), [int(x) for x in d.get('sources', []) if str(x).isdigit()]
    except (ValueError, AttributeError, TypeError):
        return (text or '').strip(), []
