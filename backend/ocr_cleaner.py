import re
from typing import List, Dict, Any, Tuple, Optional
import wordsegment

wordsegment.load()
# Spellchecking support
from spellchecker import SpellChecker
_spell = SpellChecker()

COMMON_ENGLISH_WORDS = {
    "THE", "OF", "AND", "A", "TO", "IN", "IS", "YOU", "THAT", "IT", "HE", "WAS", "FOR",
    "ON", "ARE", "AS", "WITH", "HIS", "THEY", "I", "AT", "BE", "THIS", "HAVE", "FROM",
    "OR", "ONE", "HAD", "BY", "WORD", "BUT", "NOT", "WHAT", "ALL", "WERE", "WE", "WHEN",
    "YOUR", "CAN", "SAID", "THERE", "USE", "AN", "EACH", "WHICH", "SHE", "DO", "HOW",
    "THEIR", "IF", "WILL", "UP", "OTHER", "ABOUT", "OUT", "MANY", "THEN", "THEM", "THESE",
    "SO", "SOME", "HER", "WOULD", "MAKE", "LIKE", "HIM", "INTO", "TIME", "HAS", "LOOK",
    "TWO", "MORE", "WRITE", "GO", "SEE", "NUMBER", "NO", "WAY", "COULD", "PEOPLE", "MY",
    "THAN", "FIRST", "WATER", "BEEN", "CALL", "WHO", "OIL", "ITS", "NOW", "FIND", "LONG",
    "DOWN", "DAY", "DID", "GET", "COME", "MADE", "MAY", "PART", "OVER", "NEW", "SOUND",
    "TAKE", "ONLY", "LITTLE", "WORK", "KNOW", "PLACE", "YEAR", "LIVE", "ME", "BACK",
    "GIVE", "MOST", "VERY", "AFTER", "THINGS", "OUR", "JUST", "NAME", "GOOD", "SENTENCE",
    "MAN", "THINK", "SAY", "GREAT", "WHERE", "HELP", "THROUGH", "MUCH", "BEFORE", "LINE",
    "RIGHT", "TOO", "MEAN", "OLD", "ANY", "SAME", "TELL", "BOY", "FOLLOW", "CAME", "WANT",
    "SHOW", "ALSO", "AROUND", "FORM", "THREE", "SMALL", "SET", "PUT", "END", "DOES",
    "ANOTHER", "WELL", "LARGE", "MUST", "BIG", "EVEN", "SUCH", "BECAUSE", "TURN", "HERE",
    "WHY", "ASK", "WENT", "MEN", "READ", "NEED", "LAND", "DIFFERENT", "HOME", "US", "MOVE",
    "TRY", "KIND", "HAND", "PICTURE", "AGAIN", "CHANGE", "OFF", "PLAY", "SPELL", "AIR",
    "AWAY", "HOUSE", "POINT", "PAGE", "LETTER", "MOTHER", "ANSWER", "FOUND", "STUDY",
    "STILL", "LEARN", "SHOULD", "AMERICA", "WORLD", "HIGH", "EVERY", "NEAR", "ADD", "FOOD",
    "BETWEEN", "OWN", "BELOW", "COUNTRY", "PLANT", "LAST", "SCHOOL", "FATHER", "KEEP",
    "TREES", "NEVER", "START", "CITY", "EARTH", "EYES", "LIGHT", "THOUGHT", "HEAD", "UNDER",
    "STORY", "SAW", "LEFT", "DON'T", "FEW", "WHILE", "ALONG", "MIGHT", "CLOSE", "SOMETHING",
    "SEEM", "NEXT", "HARD", "OPEN", "EXAMPLE", "BEGIN", "LIFE", "ALWAYS", "THOSE", "BOTH",
    "PAPER", "TOGETHER", "GOT", "GROUP", "OFTEN", "RUN", "IMPORTANT", "UNTIL", "CHILDREN",
    "SIDE", "FEET", "CAR", "MILE", "NIGHT", "WALK", "WHITE", "SEA", "BEGAN", "GROW", "TOOK",
    "RIVER", "FOUR", "CARRY", "STATE", "ONCE", "BOOK", "HEAR", "STOP", "WITHOUT", "SECOND",
    "LATE", "MISS", "IDEA", "ENOUGH", "EAT", "FACE", "WATCH", "FAR", "INDIANS", "REAL",
    "ALMOST", "LET", "ABOVE", "GIRL", "SOMETIMES", "MOUNTAINS", "CUT", "YOUNG", "TALK",
    "SOON", "LIST", "SONG", "BEING", "LEAVE", "FAMILY", "IT'S", "HEAVY", "KNIGHT", "SWORD",
    "SAINT", "LEVEL", "SKILL", "CLASS", "STATUS", "DUNGEON", "MONSTER", "MAGIC", "POWER",
    "HEARTLESS", "BASTARD", "EXILE", "BANISH", "STRENGTH", "SHIELD", "DEFENSE", "ATTACK",
    "MASTER", "LORD", "PRIEST", "GUILD", "QUEST", "ADVENTURER", "CEREMONY", "DIVINE", "BLESSING"
}

KNOWN_SFX = {
    "EINN", "GYAA", "KSHH", "ZZZT", "BAM", "BOOM", "SLASH", "SWOOSH", "CLANG", "RUMBLE",
    "DOKI", "DOKI DOKI", "THUMP", "GASP", "SNAP", "CRASH", "WHOOSH", "GOGOGO", "MENACING",
    "DON", "DODODO", "SHING", "CLIK", "CLAK", "PSSH", "FWIP", "WHAM", "BWAA", "ZAP"
}

def is_vertical_aspect(width: float, height: float) -> bool:
    """
    Roadmap Section 4: Vertical Text Detection
    Checks if bounding box height exceeds width * 1.8.
    """
    if width <= 0:
        return False
    return (height / float(width)) > 1.8

def detect_bubble_orientation(xmin: float, ymin: float, xmax: float, ymax: float, text: str = "") -> str:
    """
    Determines whether a bounding box represents vertical or horizontal text.
    In manga, vertical dialogue bubbles have an aspect ratio height > width * 1.8
    (or height:width >= 1.25 for multi-line columns), or consist of single-character stacked vertical columns.
    """
    w = max(1.0, xmax - xmin)
    h = max(1.0, ymax - ymin)
    
    # Text character stacking clue (e.g. single characters or newlines)
    if text:
        stripped = text.strip()
        lines = [l for l in stripped.splitlines() if l.strip()]
        if len(lines) >= 2 and (sum(len(l) for l in lines) / len(lines)) <= 2.0:
            return "vertical"

    if is_vertical_aspect(w, h) or h >= w * 1.25:
        return "vertical"
    return "horizontal"

def reconstruct_vertical_lines(lines: List[str]) -> str:
    """
    Character-Level & Columnar Vertical Reconstruction:
    - Normalizes vertical/fullwidth punctuation (！, ？, …, ー, ⋮, ｜).
    - Detects single-character vertical stacks and syllables (e.g. W, H, A, T, ? -> WHAT?).
    - Preserves trailing sentence punctuation (!, ?, ., ...) across word segmentation.
    - CJK-aware: joins CJK ideograms without spaces, Latin words with proper spacing.
    - Handles word-hyphen breaks across vertical line breaks (e.g. 'UN-' + 'FORGIVABLE').
    """
    if not lines:
        return ""

    # 1. Normalize vertical fullwidth characters
    normalized = []
    for raw in lines:
        s = raw.strip()
        if not s:
            continue
        s = s.replace("！", "!").replace("？", "?").replace("…", "...").replace("〜", "~")
        s = s.replace("ー", "-").replace("｜", "|").replace("⋮", "...")
        normalized.append(s)

    if not normalized:
        return ""

    # Check for CJK characters (Japanese, Chinese, Korean)
    has_cjk = any(
        any('\u4e00' <= char <= '\u9fff' or '\u3040' <= char <= '\u30ff' or '\uac00' <= char <= '\ud7af' for char in l)
        for l in normalized
    )

    if has_cjk:
        # CJK vertical lines are read top-to-bottom without spaces
        return "".join(normalized)

    # 2. English / Latin text processing
    total_chars = sum(len(l) for l in normalized)
    avg_chars = total_chars / len(normalized)

    # If average characters per line is <= 2.8, this is a vertical single-character or syllable stack
    if avg_chars <= 2.8:
        current_word = ""
        words = []
        for l in normalized:
            # Punctuation attaches to the current word
            if l in {".", "!", "?", ",", "-", "~", "..."}:
                if current_word:
                    current_word += l
                    words.append(current_word)
                    current_word = ""
                else:
                    if words:
                        words[-1] += l
                    else:
                        words.append(l)
            else:
                current_word += l

        if current_word:
            words.append(current_word)

        reconstructed = " ".join(words)
        # Re-segment if single-character stack glued multiple words without losing punctuation
        tokens = reconstructed.split()
        final_tokens = []
        for tok in tokens:
            trailing_punc = ""
            punc_match = re.search(r'([.!?,\-~]+)$', tok)
            if punc_match:
                trailing_punc = punc_match.group(1)
                base_tok = tok[:-len(trailing_punc)]
            else:
                base_tok = tok

            if len(base_tok) >= 6 and base_tok.upper() not in COMMON_ENGLISH_WORDS:
                segs = wordsegment.segment(base_tok)
                if len(segs) > 1:
                    seg_joined = " ".join(segs).upper() if base_tok.isupper() else " ".join(segs)
                    final_tokens.append(f"{seg_joined}{trailing_punc}")
                    continue
            final_tokens.append(tok)
        return " ".join(final_tokens)

    # 3. Standard multi-line vertical reading with hyphen re-joining
    stitched_lines = []
    for idx, l in enumerate(normalized):
        if stitched_lines and stitched_lines[-1].endswith("-"):
            stitched_lines[-1] = stitched_lines[-1][:-1] + l
        else:
            stitched_lines.append(l)

    return " ".join(stitched_lines)

def is_valid_english_word_or_compound(token: str) -> bool:
    w = token.strip().lower()
    if not w:
        return False
    if w in _spell or w.upper() in COMMON_ENGLISH_WORDS:
        return True
    segs = wordsegment.segment(w)
    if len(segs) > 1 and all(s in _spell or s in ['a', 'i'] for s in segs):
        return True
    return False

def is_likely_sfx_or_noise(text: str) -> bool:
    """
    Detects isolated comic sound effects (SFX) like EINN, GYAA, KSHH, ZZZT,
    or random single-char OCR artifacts that shouldn't be read as character speech.
    Uses SpellChecker and wordsegment to avoid dropping valid short dialogue words.
    """
    t = text.strip().upper()
    if not t:
        return True

    clean_alpha = re.sub(r'[^A-Z]', '', t)
    if clean_alpha in KNOWN_SFX:
        return True

    words = re.findall(r'[A-Za-z]+', t)
    if not words:
        return True

    # Check if text is enclosed in angle brackets, brackets, or quotes (system box, stat, or quoted speech)
    if (t.startswith("<") and t.endswith(">")) or (t.startswith("[") and t.endswith("]")) or \
       (t.startswith("【") and t.endswith("】")) or (t.startswith("《") and t.endswith("》")) or \
       (t.startswith("〈") and t.endswith("〉")) or (t.startswith('"') and t.endswith('"')) or \
       (t.startswith("“") and t.endswith("”")):
        return False

    # If any word or compound in the phrase is a recognized valid English word or preserved acronym
    if any(is_valid_english_word_or_compound(w) or w in PRESERVE_UPPERCASE for w in words):
        return False

    # Repeated consonant noise patterns e.g. "ZZZZ", "SHHH", "GRRR", "NNN"
    if len(clean_alpha) >= 3 and len(set(clean_alpha)) == 1 and clean_alpha[0] not in {'A', 'E', 'I', 'O', 'U'}:
        return True

    # If 1-4 chars and not recognized in dictionary
    if len(clean_alpha) <= 4:
        return True

    return False

PRESERVE_UPPERCASE = {
    "VR", "VRMMO", "RPG", "MMO", "MMORPG", "NPC", "HP", "MP", "SP", "EXP", "LV", "LVL",
    "UI", "HUD", "ID", "OK", "KO", "AI", "PC", "TV", "CEO", "FBI", "CIA", "USA", "UK",
    "STR", "DEF", "ATK", "AGI", "INT", "VIT", "DEX", "LUK", "DPS", "AOE", "DOT", "CD", "PVP", "PVE"
}

KNOWN_PROPER_NOUNS = {
    "ELMA", "EDVAN", "MARIS", "RONDALMIS", "NEKOKO", "BUROKKO", "JAGIA"
}

CREDITS_PATTERNS = [
    r'\b(ORIGINAL|MANGA|CHARACTER\s*DRAFT|CHARACTERDRAFT|STORY|ART|AUTHOR|ILLUSTRAT\w*|TRANSLAT\w*|TYPESET\w*|PROOFREAD\w*|CLEAN\w*|REDRAW\w*|SCANLAT\w*|RAW\s+PROVIDER|SERIALIZED\s+IN)\s*:',
    r'\b(DISCORD\.GG|PATREON\.COM|KO-FI\.COM|BUY\s+ME\s+A\s+COFFEE|DONATE\s+TO|HTTP[S]?://|WWW\.)',
    r'\bJOIN\s+(OUR\s+)?DISCORD\b',
    r'\bTRANSLATED\s+BY\b',
    r'\bTYPESET\s+BY\b',
    r'\bCLEANED\s+BY\b',
    r'\bPROOFREAD\s+BY\b',
    r'\bRELEASED\s+BY\b',
    r'\bSCANLATION\b',
    r'\bALL\s+RIGHTS\s+RESERVED\b'
]

def is_credits_or_metadata(text: str) -> bool:
    """
    Detects scanlation credits, staff roles, cover page splash metadata,
    watermarks, discord invites, and corrupted title card OCR lines.
    """
    t = text.strip()
    if not t:
        return False

    for pat in CREDITS_PATTERNS:
        if re.search(pat, t, re.IGNORECASE):
            return True

    # Count multiple credit/staff markers even without colons
    upper = t.upper()
    credit_keywords = ["ORIGINAL", "MANGA", "CHARACTERDRAFT", "AUTHOR", "ILLUSTRATION", "PUBLISHER", "TRANSLATOR"]
    kw_count = sum(1 for kw in credit_keywords if kw in upper)
    if kw_count >= 2:
        return True

    # Check for cover logo title repeating on splash page with corrupted OCR
    if any(k in upper for k in ["ORIGINAL:NEKOKO", "MANGA:BU ROKKO", "CHARACTERDRAFT:"]):
        return True

    return False

def smart_truecase(text: str) -> str:
    """
    Converts predominantly UPPERCASE manga OCR text into natural English sentence casing.
    Fixes the common TTS issue where words like 'IT' or 'US' get spelled out letter-by-letter
    ('I T' or 'U.S.'), while preserving legitimate gaming acronyms (VR, VRMMO, HP, MP),
    proper pronouns ('I', 'I'm', 'I've'), contractions, and proper nouns.
    """
    if not text:
        return ""

    alpha_chars = [c for c in text if c.isalpha()]
    if not alpha_chars:
        return text

    upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)

    # If text is already mixed or lowercase, still fix isolated uppercase IT or US that cause TTS issues
    if upper_ratio < 0.65:
        fixed = re.sub(r'\bIT\b', 'it', text)
        fixed = re.sub(r'\bUS\b', 'us', fixed)
        if fixed and fixed[0].islower():
            fixed = fixed[0].upper() + fixed[1:]
        return fixed

    tokens = re.findall(r"[A-Za-z0-9']+|[^A-Za-z0-9']+", text)
    result = []
    new_sentence = True

    for tok in tokens:
        if not tok.strip():
            result.append(tok)
            continue

        if not any(c.isalnum() for c in tok):
            result.append(tok)
            if any(p in tok for p in ['.', '!', '?', '\n']):
                new_sentence = True
            continue

        upper_tok = tok.upper()

        # 1. Preserved acronyms (e.g. VR, HP, MP, EXP)
        if upper_tok in PRESERVE_UPPERCASE:
            result.append(upper_tok)
            new_sentence = False
            continue

        # 2. Known proper nouns
        if upper_tok in KNOWN_PROPER_NOUNS:
            result.append(upper_tok.capitalize())
            new_sentence = False
            continue

        # 3. Personal pronoun 'I' and its contractions
        if upper_tok in {"I", "I'M", "I'VE", "I'LL", "I'D"}:
            if upper_tok == "I":
                result.append("I")
            elif upper_tok == "I'M":
                result.append("I'm")
            elif upper_tok == "I'VE":
                result.append("I've")
            elif upper_tok == "I'LL":
                result.append("I'll")
            elif upper_tok == "I'D":
                result.append("I'd")
            new_sentence = False
            continue

        # 4. Handle contractions like DON'T, CAN'T, THAT'S, IT'S, WASN'T
        if "'" in tok:
            parts = tok.split("'")
            if len(parts) == 2:
                p1, p2 = parts[0], parts[1]
                if new_sentence:
                    word = p1.capitalize() + "'" + p2.lower()
                else:
                    word = p1.lower() + "'" + p2.lower()
                result.append(word)
                new_sentence = False
                continue

        # 5. Standard word
        if new_sentence:
            result.append(tok.capitalize())
            new_sentence = False
        else:
            result.append(tok.lower())

    res_str = "".join(result)
    res_str = re.sub(r'\bi\b', 'I', res_str)
    res_str = re.sub(r"\bi'(m|ve|ll|d)\b", r"I'\1", res_str)
    return res_str

def normalize_text_for_tts(text: str) -> str:
    """
    Sanitizes and normalizes text immediately prior to TTS speech synthesis.
    Applies OCR de-concatenation, smart truecasing, guarantees 'IT' and 'US' are never spelled out as initialisms,
    preserves dialogue inside angle brackets and quotes, and strips rogue SSML tags.
    """
    if not text:
        return ""

    # Strip only actual SSML tags (preventing destruction of manga bracketed dialogue like <STATUS>)
    clean = re.sub(r'</?(?:speak|voice|prosody|mstts:[a-z-]+|break|emphasis|say-as|phoneme|sub|audio|p|s|mark)(?:\s+[^>]*)?>', ' ', text, flags=re.I)

    # Convert manga bracketed terms to cleanly spoken text (preserve content inside!)
    clean = re.sub(r'[<《〈【]([^>》〉】]+)[>》〉】]', r' \1 ', clean)
    # Clean any leftover stray brackets
    clean = re.sub(r'[<《〈【>》〉】]', ' ', clean)

    # Normalize doubled quotes
    clean = re.sub(r'"{2,}', '"', clean)
    clean = re.sub(r"'{2,}", "'", clean)
    clean = re.sub(r'\s+', ' ', clean).strip()

    # Pre-clean OCR concatenated tokens and noise glyphs (e.g. BUTIF -> BUT IF, Butifthat's -> But if that's)
    clean = clean_manga_ocr_text(clean)

    # Clean leftover digit noise like "i4 still" -> "I still"
    clean = re.sub(r'\b[Ii][0-9]\s+([A-Za-z]+)\b', r'I \1', clean)

    # Apply smart truecasing
    tc = smart_truecase(clean)

    # Secondary safeguard for acronym confusion in TTS (Kokoro/Edge-TTS)
    tc = re.sub(r'\bIT\b', 'it', tc)
    tc = re.sub(r'\bUS\b', 'us', tc)

    # Ensure sentence begins with capital letter
    if tc and tc[0].islower():
        tc = tc[0].upper() + tc[1:]

    return tc

def classify_text_type(text: str, bbox: Optional[List[float]] = None) -> str:
    """
    Roadmap 9.6 & 9.9 Scene Text & Dialogue Classification:
    Categorizes text into: 'dialogue', 'narration', 'sfx', 'system_box', 'scene_text', 'credits'.
    """
    t = text.strip()
    upper = t.upper()

    if is_credits_or_metadata(t):
        return "credits"

    if is_likely_sfx_or_noise(t):
        return "sfx"

    # Status / System boxes (e.g. [Class: Heavy Knight], [Skill: Shield Bash], <Status>, <Fireball>)
    if (t.startswith("[") and t.endswith("]")) or \
       (t.startswith("<") and t.endswith(">")) or \
       (t.startswith("【") and t.endswith("】")) or \
       (t.startswith("《") and t.endswith("》")) or \
       (t.startswith("〈") and t.endswith("〉")) or \
       any(k in upper for k in ["STATUS", "SKILL:", "CLASS:", "LEVEL:", "HP:", "MP:", "SKILL TREE"]):
        return "system_box"

    # Scene banner / Location / Chapter title text
    if any(upper.startswith(k) for k in ["CHAPTER ", "EPISODE ", "MEANWHILE", "THREE YEARS LATER", "AT THAT TIME", "LOCATION:"]):
        return "scene_text"

    # Quoted speech is always dialogue
    if (t.startswith('"') and t.endswith('"')) or (t.startswith("“") and t.endswith("”")):
        return "dialogue"

    # Narration Box (rectangular exposition, often long without quotes, or descriptive past-tense)
    if len(t.split()) > 14 and not any(q in t for q in ['"', "'", "!", "?"]):
        return "narration"

    return "dialogue"

KNOWN_NEG_STEMS = {
    "DOESN", "DIDN", "WASN", "WEREN", "ISN", "AREN", "HASN", "HAVEN", "HADN",
    "COULDN", "WOULDN", "SHOULDN", "DON", "CAN", "WON", "AIN"
}

VALID_CONTRACTIONS = {
    "DON'T", "CAN'T", "WON'T", "AIN'T", "DIDN'T", "DOESN'T", "ISN'T", "AREN'T",
    "WASN'T", "WEREN'T", "HASN'T", "HAVEN'T", "HADN'T", "COULDN'T", "WOULDN'T",
    "SHOULDN'T", "THAT'S", "IT'S", "WHAT'S", "THERE'S", "HERE'S", "WHERE'S",
    "WHO'S", "WHEN'S", "HOW'S", "WHY'S", "HE'S", "SHE'S", "LET'S", "ONE'S",
    "I'M", "YOU'RE", "WE'RE", "THEY'RE", "I'VE", "YOU'VE", "WE'VE", "THEY'VE",
    "I'LL", "YOU'LL", "HE'LL", "SHE'LL", "WE'LL", "THEY'LL", "THAT'LL",
    "I'D", "YOU'D", "HE'D", "SHE'D", "WE'D", "THEY'D"
}

def split_compound_with_apostrophe(word: str) -> Optional[str]:
    """
    Splits compound tokens that fuse words with apostrophe contractions.
    e.g. BUTIFTHAT'S -> BUT IF THAT'S, ANDTHAT'S -> AND THAT'S, WHATIFIT'S -> WHAT IF IT'S.
    Preserves legitimate single-word contractions (DON'T, THAT'S, IT'S, etc.).
    """
    if "'" not in word:
        return None
    if word.upper() in VALID_CONTRACTIONS:
        return None
    parts = word.split("'")
    if len(parts) != 2:
        return None
    stem, suffix = parts[0], parts[1]

    # Handle n't contractions like ANDWASN'T, BUTCAN'T, ANDDIDN'T, BUTDON'T
    if suffix.upper() == 'T' and stem.upper().endswith('N'):
        if stem.upper() in KNOWN_NEG_STEMS:
            return None
        base_stem = stem[:-1]  # strip 'N' e.g. ANDWAS from ANDWASN
        segs = wordsegment.segment(base_stem)
        if len(segs) > 1 and all(s in _spell or s in ['a', 'i'] for s in segs):
            last_s = segs[-1].upper()
            if last_s == 'CA':
                last_w = "CAN'T"
            elif last_s == 'WO':
                last_w = "WON'T"
            else:
                last_w = last_s + "N'T"
            if word.isupper():
                return " ".join(s.upper() for s in segs[:-1]) + " " + last_w
            elif word[0].isupper():
                return segs[0].capitalize() + (" " + " ".join(s.lower() for s in segs[1:-1]) if len(segs) > 1 else "") + " " + last_w.lower()
            else:
                return " ".join(segs[:-1]) + " " + last_w.lower()

    if stem.lower() in _spell or len(stem) <= 3 or stem.upper() in KNOWN_NEG_STEMS:
        return None
    segs = wordsegment.segment(stem)
    if len(segs) > 1 and all(s in _spell or s in ['a', 'i'] for s in segs):
        if word.isupper():
            return " ".join(s.upper() for s in segs[:-1]) + " " + segs[-1].upper() + "'" + suffix
        elif word[0].isupper():
            return segs[0].capitalize() + " " + " ".join(s.lower() for s in segs[1:]) + "'" + suffix.lower()
        else:
            return " ".join(segs[:-1]) + " " + segs[-1] + "'" + suffix
    return None

def clean_manga_ocr_text(raw_text: str) -> str:
    """
    Cleans raw OCR text:
    - Punctuation spacing & normalization
    - Common manga typo / OCR confusion repairs
    - Compound token segmentation (BASTARDOFA -> BASTARD OF A, BUTIF -> BUT IF)
    - Contraction compound splitting (BUTIFTHAT'S -> BUT IF THAT'S)
    - Contraction restoration (IVE -> I'VE)
    """
    if not raw_text:
        return ""
    
    # 1. Normalize unicode quotes, dashes, and CJK/special brackets
    text = raw_text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("「", '"').replace("」", '"')
    text = text.replace("『", '"').replace("』", '"')
    text = text.replace("«", '"').replace("»", '"')
    text = text.replace("‹", '"').replace("›", '"')
    text = text.replace("《", '<').replace("》", '>')
    text = text.replace("〈", '<').replace("〉", '>')
    text = text.replace("【", '[').replace("】", ']')
    text = text.replace("″", '"').replace("‶", '"')
    text = re.sub(r'"{2,}', '"', text)
    text = re.sub(r"'{2,}", "'", text)
    text = text.replace("—", " - ").replace("–", " - ")

    # 1b. Boundary spacing around glued quotes and brackets: "DEJAVU"IN -> "DEJAVU" IN, THE<DIVINE -> THE <DIVINE
    text = re.sub(r'([A-Za-z0-9])([<\[])', r'\1 \2', text)
    text = re.sub(r'([>\]])([A-Za-z0-9])', r'\1 \2', text)
    text = re.sub(r'("|\')([A-Za-z0-9\'-]+)("|\')([A-Za-z0-9])', r'\1\2\3 \4', text)
    text = re.sub(r'([A-Za-z0-9])("|\')([A-Za-z0-9\'-]+)("|\')', r'\1 \2\3\4', text)

    # 2. Punctuation spacing: "FATHER.WHAT" -> "FATHER. WHAT", "HOME,FAMILY" -> "HOME, FAMILY", "CLASS:HEAVY" -> "CLASS: HEAVY"
    text = re.sub(r'([.,!?:;])([A-Za-z])', r'\1 \2', text)
    text = re.sub(r'([A-Za-z])([.,!?:;])([A-Za-z])', r'\1\2 \3', text)

    # 2b. Clean spurious colons attached to common words/stopwords (e.g. "THE:CASE" -> "THE CASE")
    text = re.sub(
        r'\b(THE|AND|BUT|FOR|IN|ON|WITH|OF|TO|A|AN|IS|WAS|ARE|WERE|IT|THAT|THIS|HE|SHE|THEY|WE|YOU|MY|YOUR|HIS|HER|OUR|WHAT|WHEN|WHERE|WHY|HOW|IF)\s*:\s*',
        r'\1 ',
        text,
        flags=re.I
    )

    # 2c. Clean isolated noise glyphs/digits glued to personal pronoun 'I' (e.g. "I4STILL" -> "I STILL", "I4 still" -> "I still")
    text = re.sub(r'\bI[0-9]+([A-Za-z]+)\b', r'I \1', text, flags=re.I)
    text = re.sub(r'\b[Ii][0-9]\s+([A-Za-z]+)\b', r'I \1', text)
    
    # 2d. Contraction word spacing: "COULDN'TEVEN" -> "COULDN'T EVEN", "LIKEI'VE" -> "LIKE I'VE"
    text = re.sub(r"([A-Za-z]+'VE)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+'LL)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+N'T)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+'M)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+'S)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+'D)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+'RE)([A-Za-z]+)", r'\1 \2', text, flags=re.I)
    text = re.sub(r"([A-Za-z]+)(I'M\b|I'VE\b|I'LL\b|I'D\b)", r'\1 \2', text, flags=re.I)
    
    # 3. Frequent Manga OCR confusion corrections
    text = re.sub(r'\bNMY\b', 'IN MY', text, flags=re.I)
    text = re.sub(r'\bWNI\b', 'IN MY', text, flags=re.I)
    text = re.sub(r'\bASI\b', 'AS', text, flags=re.I)
    text = re.sub(r'\bASITHE\b', 'AS THE', text, flags=re.I)
    text = re.sub(r'([A-Z]{2,})[f|!|l]([A-Z]{2,})', r'\1 \2', text)
    text = re.sub(r'([A-Za-z]{2,})\?([A-Za-z]{2,})', r'\1 \2', text)
    text = re.sub(r'\bHEAVY\s+NIGHT\b', 'HEAVY KNIGHT', text, flags=re.I)
    text = re.sub(r'\bMYJHOME\b', 'MY HOME', text, flags=re.I)
    text = re.sub(r'\b1\s+STILL\b', 'I STILL', text, flags=re.I)
    text = re.sub(r'\b1M\b', "I'M", text, flags=re.I)
    text = re.sub(r'\bTOTHE\b', "TO THE", text, flags=re.I)
    text = re.sub(r'\bTHISWORLD\b', "THIS WORLD", text, flags=re.I)
    text = re.sub(r'\bHISTORYAND\b', "HISTORY AND", text, flags=re.I)
    text = re.sub(r'\bNAMEOF\b', "NAME OF", text, flags=re.I)
    text = re.sub(r'\bTHECITY\b', "THE CITY", text, flags=re.I)
    text = re.sub(r'\b6[Yy]\b', 'BY', text)
    text = re.sub(r'\bANO1\b', 'AND I', text)
    text = re.sub(r'\bED\s+VAN\b', 'EDVAN', text, flags=re.I)
    text = re.sub(r'\bCHILO\b', 'CHILD', text, flags=re.I)
    text = re.sub(r'\bWASNT\b', "WASN'T", text, flags=re.I)
    text = re.sub(r'\bTOBE\b', "TO BE", text, flags=re.I)
    text = re.sub(r'\bISA\b', "IS A", text, flags=re.I)
    text = re.sub(r'\bOFTHE\b', "OF THE", text, flags=re.I)
    
    # 4. Intelligent English Word Segmentation on compound tokens
    tokens = text.split()
    cleaned_tokens = []
    
    for tok in tokens:
        # Separate punctuation wrappers: e.g. "(IVELOSTEVERYTHING,"
        m = re.match(r'^([^A-Za-z0-9]*)([A-Za-z0-9\'-]+)([^A-Za-z0-9]*)$', tok)
        if not m:
            cleaned_tokens.append(tok)
            continue
            
        prefix, word, suffix = m.groups()
        upper_word = word.upper()
        
        # Handle contractions or apostrophe compounds (e.g. BUTIFTHAT'S -> BUT IF THAT'S)
        if "'" in word:
            split_apos = split_compound_with_apostrophe(word)
            if split_apos:
                cleaned_tokens.append(f"{prefix}{split_apos}{suffix}")
                continue
            cleaned_tokens.append(f"{prefix}{word}{suffix}")
            continue

        # If already known common word, don't touch
        if upper_word in COMMON_ENGLISH_WORDS:
            cleaned_tokens.append(f"{prefix}{word}{suffix}")
            continue
            
        # Segment concatenated words (e.g. BASTARDOFA -> BASTARD OF A, BUTIF -> BUT IF, THATYOU -> THAT YOU)
        if len(word) >= 3 and word.lower() not in _spell:
            segs = wordsegment.segment(word)
            if len(segs) > 1 and all(len(s) >= 2 or s in ['a', 'i'] for s in segs):
                # Reconstruct capitalized words preserving case format
                if word.isupper():
                    segmented = " ".join(s.upper() for s in segs)
                elif word[0].isupper():
                    segmented = segs[0].capitalize() + " " + " ".join(s.lower() for s in segs[1:])
                else:
                    segmented = " ".join(segs)
                cleaned_tokens.append(f"{prefix}{segmented}{suffix}")
                continue
                
        cleaned_tokens.append(f"{prefix}{word}{suffix}")
        
    res = " ".join(cleaned_tokens)
    
    # 5. Standard contraction restoration
    res = re.sub(r'\bIVE\b', "I'VE", res, flags=re.I)
    res = re.sub(r'\bIM\b', "I'M", res, flags=re.I)
    res = re.sub(r'\bDONT\b', "DON'T", res, flags=re.I)
    res = re.sub(r'\bCANT\b', "CAN'T", res, flags=re.I)
    res = re.sub(r'\bWONT\b', "WON'T", res, flags=re.I)
    res = re.sub(r'\bDIDNT\b', "DIDN'T", res, flags=re.I)
    res = re.sub(r'\bISNT\b', "ISN'T", res, flags=re.I)
    res = re.sub(r'\bARENT\b', "AREN'T", res, flags=re.I)
    res = re.sub(r'\bTHATS\b', "THAT'S", res, flags=re.I)
    res = re.sub(r'\bWHATS\b', "WHAT'S", res, flags=re.I)
    res = re.sub(r'\bTHERES\b', "THERE'S", res, flags=re.I)
    res = re.sub(r'\bWHERES\b', "WHERE'S", res, flags=re.I)
    res = re.sub(r'\bCOULDNT\b', "COULDN'T", res, flags=re.I)
    res = re.sub(r'\bWOULDNT\b', "WOULDN'T", res, flags=re.I)
    res = re.sub(r'\bSHOULDNT\b', "SHOULDN'T", res, flags=re.I)
    res = re.sub(r'\bHAVENT\b', "HAVEN'T", res, flags=re.I)
    res = re.sub(r'\bHASNT\b', "HASN'T", res, flags=re.I)
    res = re.sub(r'\bWASNT\b', "WASN'T", res, flags=re.I)
    res = re.sub(r'\bWERENT\b', "WEREN'T", res, flags=re.I)
    res = re.sub(r'\bTHATLL\b', "THAT'LL", res, flags=re.I)
    res = re.sub(r'\bYOULL\b', "YOU'LL", res, flags=re.I)
    
    # Collapse multiple spaces
    res = re.sub(r'\s+', ' ', res).strip()
    return res

def enhance_ocr_text(raw_text: str) -> str:
    """Enhance OCR text by applying cleaning and spellchecking."""
    cleaned = clean_manga_ocr_text(raw_text)
    # Apply spellchecking to words not in common list
    words = cleaned.split()
    corrected = []
    for w in words:
        core = re.sub(r'[^A-Za-z]', '', w)
        if not core or core.upper() in COMMON_ENGLISH_WORDS or len(core) <= 3:
            corrected.append(w)
            continue
        suggestion = _spell.correction(core)
        if suggestion and suggestion.lower() != core.lower():
            corrected_word = w.replace(core, suggestion)
            corrected.append(corrected_word)
        else:
            corrected.append(w)
    return " ".join(corrected)

def compute_ocr_confidence_level(score: float) -> Tuple[str, str]:
    """
    Roadmap 9.7 OCR Confidence Heatmap:
    Green  > 90%
    Yellow 75 - 90%
    Red    < 75%
    """
    if score >= 0.90:
        return "high", "#10b981"   # Green
    elif score >= 0.75:
        return "medium", "#f59e0b" # Yellow
    else:
        return "low", "#ef4444"    # Red

if __name__ == "__main__":
    samples = [
        ("EINN", True),
        ("THAT BASTARDOFA FATHER.WHAT AHEARTLESS", False),
        ("IVELOSTEVERYTHING MYJHOME,FAMILY AND.FRIENDS.", False),
        ("BUT", False),
        ("ISTILLHAVE THE STRONGEST CLASS, HEAVY NIGHT", False),
        ("COMPARED TOTHEGAME SETTING, THISWORLD'S HISTORYAND TOPOGRAPHY ARE COMPLETELY DIFFERENT NAMEOF THECITY RONDALMIS DIFFERENT", False)
    ]
    for s, expect_noise in samples:
        is_noise = is_likely_sfx_or_noise(s)
        cleaned = clean_manga_ocr_text(s)
        enhanced = enhance_ocr_text(s)
        t_type = classify_text_type(cleaned)
        print(f"RAW:     {s}")
        print(f"NOISE?   {is_noise} (expected: {expect_noise}) | TYPE: {t_type}")
        print(f"CLEANED: {cleaned}")
        print(f"ENHANCED:{enhanced}")
        print("-" * 60)
    
    # Test vertical line reconstruction
    vertical_sample = ['W', 'H', 'A', 'T', '?']
    print(f"VERTICAL STACK: {vertical_sample} -> {reconstruct_vertical_lines(vertical_sample)}")

