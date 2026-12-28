"""内置预设光标方案定义。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class PresetDef:
    id: str
    label: str
    description: str


PRESET_DEFS: tuple[PresetDef, ...] = (
    PresetDef("neon", "霓虹光晕", "深色主体 · 青色外发光"),
    PresetDef("minimal", "极简黑白", "纯黑主体 · 白色描边"),
    PresetDef("pixel", "像素复古", "16×16 像素风 · 奶油配色"),
    PresetDef("candy", "糖果软糖", "粉紫圆润 · 柔和投影"),
    PresetDef("glacier", "冰蓝琉璃", "通透冰蓝 · 轻发光"),
)

PRESET_BY_ID = {p.id: p for p in PRESET_DEFS}
PRESETS_VERSION = 1
