<div dir="rtl">

[العودة إلى README](../../README.ar.md)

# الملفات وملفاتك الخاصة

## الملفات

| المسار | المحتوى |
|---|---|
| `skills/maestro/SKILL.md` | القواعد الأساسية |
| `skills/maestro/references/documents.md` | شغل المستندات |
| `skills/maestro/references/evidence.md` | الدليل لكل نوع مهمة |
| `skills/maestro/references/routing.md`, `briefs.md`, `verify.md` | تفاصيل التوجيه والبريف والتحقق |
| `skills/maestro/references/council.md`, `council-roster.md` | وضع المجلس ومقاعده |
| `skills/maestro/references/watch.md`, `dashboard.md`, `audit.md` | الاستهلاك والجودة، واللوحة الحيّة، وجرد الإضافات |
| `skills/maestro/references/menu.md`, `owner.md`, `evolve.md`, `capabilities.md` | القائمة، وملف المالك، والتحديث من الأدلة، واللي البيئة بتوفّره |
| `skills/maestro/references/ui.md` | صفحة الإدارة: الأقسام، واللي تقدر تكتبه، والأمان |
| `agents/` | المنفّذين الجاهزين (في الـ plugin بس) |
| `scripts/ui.py`, `scripts/ui/index.html` | صفحة إدارة محلية: النهارده والصرف والأفكار وقواعدك والإعدادات والأمان (في الـ plugin بس) |
| `scripts/inventory.py` | جرد للقراءة بس للمهارات والـ plugins وسيرفرات MCP والـ hooks المركّبة |
| `skills/maestro/references/templates/` | قوالب فاضية للدروس والسجل |
| `hooks/hooks.json`, `scripts/` | الـ hooks وسكربتات السجل المحلي (في الـ plugin بس) |
| `.claude/hooks/session-start.sh` | hook بداية الجلسة لجلسات Claude Code السحابية على الريبو ده: بيركّب `pytest` و`ruff` لو مش موجودين (للتطوير، مش جزء من الـ plugin) |
| `examples/` | أمثلة خيالية: خطة ميزة، وخطة مناقصة، وبريف لمنفّذ، وملف حالة |

## ملفاتك الخاصة

في أول تشغيل، المايسترو بيعمل `~/.claude/maestro/` وفيه:

- **`rules.md`:** تعديلاتك، زي جدول الموديلات، وحدود التشغيل، ومكان مكتبة المهارات بتاعتك.
- **`lessons.md`:** دروس التشغيلات اللي فاتت.
- **`runs.md`:** سجل المهام والموديلات والنتائج.

الملفات دي بتفضل على جهازك، وما بتترفعش في أي مكان.

</div>
