"""
youtube/heroes.py
The NDCH 3D objects (assets/heroes): which one fits a video, and its frames.

They are modelled and rendered by scripts/heroes/build.py in Blender, so they are
free, original and belong to NDCH. Gold ones suit Finance and Luxury, cyan ones Tech.
"""

from __future__ import annotations

import bisect
import functools
import re
from pathlib import Path

import numpy as np

HERO_DIR = Path(__file__).resolve().parent.parent / "assets" / "heroes"
ANGLES = [66 - 6 * k for k in range(10)] + [9 - 1.6 * k for k in range(17)]   # same list as build.py

# First match wins, so the specific subjects come before the general ones. Matched
# against the hook and title first, then the topic, then the opening lines.
RULES: list[tuple[str, str]] = [
    (r"sim[ -]?(swap|card)|e-?sim|port-?out", "sim"),
    (r"no service|no signal|dead zone|roaming", "phone_nosignal"),
    (r"qr code|qr-code|\bqr\b", "qr"),
    (r"router|wi-?fi|hotspot", "router"),
    (r"vpn|antivirus|malware|firewall|spyware", "shield"),
    (r"\btv\b|television", "tv"),
    (r"camera|webcam|doorbell|baby monitor|surveillance", "camera"),
    (r"location|gps|airtag|tracker alert|tracked|find my\b", "pin"),
    (r"photos?\b|picture|gallery|screenshot|icloud|wipe|factory reset|trade-?in", "phone_photos"),
    (r"text[- ]message|private message|read(s|ing)? your message|\btexts?\b|\bsms\b|smish|imessage|whatsapp|lock screen|group chat", "phone_text"),
    (r"phishing|gmail|e-?mail|inbox", "mail_alert"),
    (r"extension|browser|incognito|chrome|firefox|website|cookies|popup|pop-up", "laptop_blocked"),
    (r"laptop|computer|\bpc\b|macbook|windows", "laptop"),
    (r"password|passkey|passcode|2fa|two-factor|mfa|authenticator|log-?in\b|log in|hacked|login codes|smart lock|lock your|old accounts|access to your", "padlock"),
    (r"scam|spoof|fake call|caller|robocall|fraud alert|voice clon", "phone_alert"),
    (r"\bapps?\b(?! price)|phone|iphone|android|usb|charger|battery|bluetooth", "phone"),
    (r"luggage tag|name tag|fake name|false name|code name|\balias(es)?\b|incognito guest", "tag"),
    (r"\bwatch(es)?\b(?! what)|rolex|patek|timepiece", "watch"),
    (r"\bcars?\b|\bauto\b|dealer|gas pump|\blease|leasing|vehicle", "carkey"),
    (r"\btip(ping|s|ped)?\b|concierge|hotel|suite|butler|resort|valet|front desk|\bstaff\b|service worker|house manager", "bell"),
    (r"wallet|birkin|handbag|\bbags?\b|purse|leather|jacket|tailor|bespoke|cloth(es|ing)|\bcash\b", "wallet"),
    (r"suitcase|luggage|travel|flight|airline|airport|\bjets?\b|private-jet|terminal|vacation|yacht|island|\bfly\b", "suitcase"),
    (r"diamond|jewel|\bring\b|engagement", "diamond"),
    (r"champagne|\bwine|sommelier|restaurant|dinner|michelin|dining|toast|\bparty\b|weekend", "flute"),
    (r"credit score|fico|\bscore\b", "gauge"),
    (r"collector|co-?sign", "document"),
    (r"gift card|credit card|debit|\bcards?\b|\bapr\b|minimum payment|afterpay|bnpl|store card", "card"),
    (r"insurance|deductible|premium|umbrella|coverage|warranty", "umbrella"),
    (r"mortgage|\bhouses?\b|(?<!take )(?<!take-)\bhomes?\b|property|real estate|\brents?\b|mansion|\bdeed\b|move out|closing table", "house"),
    (r"\bcheck\b (is|in|bounce|clear)|direct deposit|\bmail(ed|box)?\b|invitation|\bletter\b|thank-you note|paycheck", "envelope"),
    (r"receipt|subscription|free trial|\bgym\b|\bbills?\b|refund|price|checkout|spending|budget|grocer|overdraft", "receipt"),
    (r"\btax(es|ed)?\b|\birs\b|\bw-?2\b|\b1099\b|contract|document|statement|\bform\b|\btrusts?\b|(a|your) will\b|probate|\bestate\b", "document"),
    (r"\brmd\b|due date|deadline|payday|\bfriday\b|calendar|birthday|every two weeks|\d+ months", "calendar"),
    (r"interest rate|percent|%|\bfees?\b|yield|inflation|\breturns?\b", "percent"),
    (r"\byears?\b|waiting|\bwait\b|\btime\b|retire|\b401|\bira\b|compound|patien|gratification", "hourglass"),
    (r"\bbank|fdic|savings|deposit|vault|\bsafe(ty)?\b|\bbonds?\b|emergency fund|credit union|privacy|hide", "vault"),
    (r"private club|\bclub\b|membership|members-only|invite|exclusive", "key"),
    (r"invest|\bmoney\b|salary|\braise\b|income|\$|dollar|bonus|auction|purchase|\bbuy\b|\bpay\b", "coins"),
]
TECH = {"sim", "phone_nosignal", "qr", "router", "shield", "tv", "camera", "pin", "phone_photos", "phone_text", "mail_alert",
        "laptop_blocked", "laptop", "padlock", "phone_alert", "phone"}
# When a long video has used the objects its words point to, these come next.
SPARE = {
    "finance": ("coins", "document", "calendar", "receipt", "vault", "percent", "envelope", "hourglass", "card"),
    "tech": ("phone", "padlock", "shield", "laptop", "camera", "phone_text", "router", "phone_alert", "mail_alert"),
    "luxury": ("key", "bell", "watch", "flute", "wallet", "suitcase", "diamond", "envelope", "hourglass"),
}
DEFAULT = {"finance": "dollar", "tech": "phone", "luxury": "key"}


def object_day(day) -> bool:
    """Two days on, two days off. The Finance structure test (generate_script.short_script_structure)
    switches every day; the same rhythm here would tie the two results together."""
    return day.toordinal() // 2 % 2 == 0


def available() -> set[str]:
    return {p.name for p in HERO_DIR.iterdir() if (p / "26.webp").exists()} if HERO_DIR.exists() else set()


def pick(channel: str, *texts: str, default: bool = True, avoid: tuple | list = ()) -> str | None:
    """The object for this video. Texts go from most to least telling. `avoid`: already used."""
    have = available() - set(avoid)
    if channel == "tech":                       # one family of objects per channel: cyan on Tech...
        have = have & TECH
    elif channel == "luxury":                   # ...gold on Luxury; Finance may borrow a phone
        have = have - TECH
    for text in texts:
        low = f" {(text or '').lower()} "
        for pattern, name in RULES:
            if name in have and re.search(pattern, low):
                return name
    if not default:
        return None
    for name in (DEFAULT.get(channel, "dollar"), *SPARE.get(channel, ())):
        if name in have:
            return name
    return pick(channel, *texts) if avoid else None


@functools.lru_cache(maxsize=3)
def frames(name: str, size: int) -> list[np.ndarray]:
    """Premultiplied RGBA float32 frames, one per entry in ANGLES."""
    import cv2
    from PIL import Image

    out = []
    for i in range(len(ANGLES)):
        im = np.asarray(Image.open(HERO_DIR / name / f"{i:02d}.webp").convert("RGBA")).astype(np.float32)
        a = im[..., 3:] / 255.0
        rgb = im[..., :3]
        # Blender's tone curve mutes the lit screens; bring the colour back.
        grey = rgb.mean(axis=2, keepdims=True)
        rgb = np.clip(grey + (rgb - grey) * 1.45, 0, 255)
        pm = np.concatenate([rgb * a, a * 255.0], axis=2)
        interp = cv2.INTER_AREA if size < im.shape[0] else cv2.INTER_CUBIC
        out.append(np.clip(cv2.resize(pm, (size, size), interpolation=interp), 0, 255))
    return out


def at_angle(fr: list[np.ndarray], deg: float) -> np.ndarray:
    """The frame for any angle, blended from its two neighbours."""
    asc = ANGLES[::-1]
    deg = min(max(deg, asc[0]), asc[-1])
    j = min(max(bisect.bisect_right(asc, deg) - 1, 0), len(asc) - 2)
    u = (deg - asc[j]) / (asc[j + 1] - asc[j])
    lo, hi = fr[len(asc) - 1 - j], fr[len(asc) - 2 - j]
    if u < 0.02:
        return lo
    return hi if u > 0.98 else lo * (1 - u) + hi * u
