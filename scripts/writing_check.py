"""Flag phrases that make Arabic text read like a machine wrote it (see references/writing.md).

A warning, not a verdict: it finds strings, not meaning. Exit code 1 when anything is flagged.
Usage: writing_check.py [FILE] [--max-words N]   (reads standard input when FILE is missing)
The word limit counts the email only: the notes start at a line beginning with --- or ملاحظات.
"""

import argparse
import re
import sys

PHRASES = {
    "مقدمة": (
        "في الحقيقة",
        "تجدر الإشارة",
        "من الجدير بالذكر",
        "يسعدني أن",
        "أود أن أشير",
        "لا يخفى على أحد",
        "في ظل",
    ),
    "توكيد فاضي": ("لا شك أن", "بلا أدنى شك", "من المعلوم أن"),
    "مجاملة": ("سؤال ممتاز", "سؤال رائع", "بكل سرور"),
    "قفلة": (
        "أتمنى أن يكون هذا مفيدًا",
        "أتمنى أكون ساعدتك",
        "لا تتردد في",
        "لو عندك أي سؤال",
        "نتطلع إلى",
        "أتطلع للسماع منك",
        "يجدك بخير",
    ),
    "فصحى متكلفة": (
        "نرجو التكرم",
        "بالإحاطة",
        "بالإشارة لما تقدم",
        "يرجى التفضل",
        "سوف نقوم",
        "قمنا بـ",
    ),
    "ترجمة من الإنجليزي": ("خاصتي", "خاصتك"),
    "مش كذا بس كذا": ("ليس فقط", "مش بس", "لا يقتصر"),
    "تنسيق": ("**", "—", "–"),
}
FANDEM = "يا فندم"
NOTES = re.compile(r"^\s*(?:---|ملاحظات)", re.MULTILINE)


def check(text, max_words=None):
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for kind, phrases in PHRASES.items():
            hits.extend((number, kind, p) for p in phrases if p in line)
    if text.count(FANDEM) > 1:
        hits.append((0, "عامية مفتعلة", f"«{FANDEM}» أكتر من مرة"))
    words = len(NOTES.split(text, maxsplit=1)[0].split())
    if max_words and words > max_words:
        hits.append((0, "طول", f"{words} كلمة، والحد {max_words}"))
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--max-words", type=int)
    args = ap.parse_args(argv)
    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = re.sub(r"\r\n?", "\n", sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    hits = check(text, args.max_words)
    for number, kind, what in hits:
        where = f"سطر {number}" if number else "عام"
        print(f"{where} · {kind} · {what}")
    if not hits:
        print("مفيش علامات ظاهرة (ده مش معناه إن النص كويس).")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
