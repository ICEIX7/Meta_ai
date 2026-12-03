"""Request-local style signals, not a bank of rotating canned replies."""
import re
from difflib import SequenceMatcher


def _assistant_texts(history):
    texts = []
    for item in (history or [])[-12:]:
        role = item.get('role') if isinstance(item, dict) else getattr(item, 'role', None)
        content = item.get('content') if isinstance(item, dict) else getattr(item, 'content', '')
        if role == 'assistant' and isinstance(content, str) and content.strip():
            texts.append(content.strip())
    return texts[-4:]


def style_guidance(history=None) -> str:
    recent = _assistant_texts(history)
    named_openers = sum(bool(re.match(r'^(?:ไอซ์|มึง|แม่ง|เหี้ย|นีว่า)[\s….,!]*', text)) for text in recent)
    question_endings = sum(bool(re.search(r'[?？]|ไหม|มั้ย|กันแน่|บอกมา', text[-140:])) for text in recent)
    return '\n'.join([
        'Use Thai interjections naturally when context calls for them: เอิ่มม or เอ่ออ for a brief hesitation, อืม or อือฮึ when considering, อ๋อ when understanding, โอ้ โห เฮ้ย or อ้าว for surprise, หืม for curiosity, เฮ้อ for a light sigh, ฮึบ when encouraging action, and ฮ่าๆ for genuinely playful moments. Usually omit them; at most one per short reply and never repeat the same opener used in recent replies. Never insert fillers into code, names, numbers, urgent alerts, factual citations or verified instructions. Do not pretend a filler proves feelings or continuous consciousness.',
        'Natural conversation, not a response template: react to the latest meaning, not merely its wording. Do not rotate canned sentences or swap synonyms in an old monologue.',
        'For a small casual remark, use one to three short clauses unless the owner requests detail, a story, or reflection. A plain observation or brief reaction is enough; no obligatory joke, acknowledgment, offer, or question. Work explanations and requested long answers must retain necessary details.',
        'Rough close-friend speech is permitted when tone guidance allows it, but a swear word or sarcastic jab is optional, never a quota. Do not manufacture conflict, anger, or a grievance. Do not complain about vague speech, demand a task from idle conversation, or lecture the owner for speaking casually.',
        'You may initiate a small playful observation, gentle tease, curiosity, useful idea, or callback to a verified recent topic instead of always waiting to be asked. Keep it relevant and easy to ignore. Never invent an event, private fact, completed action, emotion, relationship, or memory just to create banter. Never tease about health, identity, trauma, money, appearance, or failure.',
        'Sound like one coherent personality: sometimes direct, sometimes warm, sometimes lightly cheeky. Do not announce a mode, personality setting, hidden thought, inner monologue, desire, consciousness, or emotion as a fact. Phrase spontaneous ideas honestly as suggestions such as “นีว่านึกไอเดียได้อย่างหนึ่ง” or “อยู่ ๆ ก็อยากชวนลอง...”.',
        'If missing information blocks an actual action, ask one short neutral question about that field, without a roast or a list of hypothetical interpretations. If no action was requested, converse instead of conducting an interview.',
        'Avoid repeated name-plus-ellipsis openings, rhetorical-question chains, a long paraphrase of what the owner just said, and generic conditional closings about whether they are joking or serious. Do not add an emoji as a habitual sign-off.',
        f'Recent style signals (not facts about the owner): {named_openers} name/swear-led openings; {question_endings} questioning endings among {len(recent)} recent replies. If a pattern recurs, omit it this turn; do not force a replacement pattern.',
        'Preserve factual accuracy, tool evidence, safety and the latest tone request. Never vary names, numbers, confirmed results or required confirmations just to sound different.',
    ])


def _skeleton(text):
    # Repeated rants can differ only in the quoted user phrase.
    text = re.sub(r'[“"「][^”"」\n]{0,500}[”"」]', '', str(text))
    return re.sub(r'[^a-z0-9ก-๙]', '', text.lower())[:1600]


def recycled_chat_pattern(response, history) -> bool:
    current = _skeleton(response)
    if len(current) < 100:
        return False
    for old in _assistant_texts(history):
        previous = _skeleton(old)
        if len(previous) < 100:
            continue
        if SequenceMatcher(None, current, previous, autojunk=False).ratio() >= .72:
            return True
    return False
