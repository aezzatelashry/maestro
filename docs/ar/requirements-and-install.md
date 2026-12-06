<div dir="rtl">

[العودة إلى README](../../README.ar.md)

# المتطلبات والتركيب

## المتطلبات

- Claude Code، لأن المايسترو بيعتمد على أدوات `Agent` و`SendMessage` والـ worktrees.
- أحسن مع Fable للتخطيط. من غيره، Opus بياخد الدور ده.
- Python 3.10 أو أحدث، للـ hooks والسكربتات (مع تركيب الـ plugin بس؛ الـ skill اللي لوحدها مفيهاش). الكود مستهدف 3.10 وفحوصات الإصدار بتشتغل على 3.12. Standard library بس، ومفيش حاجة تتركّب.
- على ويندوز، أي مكان هنا مكتوب فيه `python3` استخدم launcher `py -3`. أوامر الـ hooks بترجع له لوحدها.

## التركيب

طريقتين، اختار واحدة بس:

### كـ plugin (المقترح)

جوه Claude Code:

</div>

```
/plugin marketplace add aezzatelashry/maestro
/plugin install elashry-maestro@maestro
```

<div dir="rtl">

التحديث بعدين:

</div>

```
/plugin marketplace update maestro
```

<div dir="rtl">

التشغيل: `/elashry-maestro:maestro`

### كـ skill لوحدها

الـ skill اللي لوحدها اسمها **Elashry Pro Maestro-skill** (`elashry-pro-maestro-skill`). نزّل `elashry-pro-maestro-skill.zip` من [آخر release](https://github.com/aezzatelashry/maestro/releases/latest) وفكّه جوه `~/.claude/skills/`، أو شغّل الأوامر اللي تحت.

للتحديث، امسح `~/.claude/skills/elashry-pro-maestro-skill` وكرّر نفس الخطوات.

macOS / Linux:

</div>

```bash
curl -L -o /tmp/elashry-pro-maestro-skill.zip https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/elashry-pro-maestro-skill.zip -d ~/.claude/skills
```

<div dir="rtl">

Windows (PowerShell):

</div>

```powershell
Invoke-WebRequest https://github.com/aezzatelashry/maestro/releases/latest/download/elashry-pro-maestro-skill.zip -OutFile "$env:TEMP\elashry-pro-maestro-skill.zip"
Expand-Archive "$env:TEMP\elashry-pro-maestro-skill.zip" "$HOME\.claude\skills" -Force
```

<div dir="rtl">

التشغيل: `/elashry-pro-maestro-skill`

</div>
