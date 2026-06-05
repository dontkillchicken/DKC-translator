import json
import sys
from pathlib import Path


def get_app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = get_app_root()

CONFIG_FILE = PROJECT_ROOT / "translator_config.json"
LOG_FILE = PROJECT_ROOT / "霸主翻译助手_日志.txt"

# 固定目录
BASE_ORIGINAL_DIR = PROJECT_ROOT / "0.霸主本体原文XML"
BASE_CN_DIR = PROJECT_ROOT / "0.霸主本体汉化XML"
MOD_OUTPUT_DIR = PROJECT_ROOT / "9.翻译MOD"

TRANSFER_ROOT_DIR = PROJECT_ROOT / "额外模块：翻译转移"
TRANSFER_OLD_SOURCE_DIR = TRANSFER_ROOT_DIR / "1.旧翻译前文件"
TRANSFER_OLD_TRANSLATED_DIR = TRANSFER_ROOT_DIR / "2.旧翻译后文件"
TRANSFER_UPLOAD_DIR = TRANSFER_ROOT_DIR / "3.需上传的翻译文件"

TEMP_EXTRACT_ROOT_DIR = PROJECT_ROOT / "额外模块：临时文本提取"
TEMP_EXTRACT_SOURCE_DIR = TEMP_EXTRACT_ROOT_DIR / "1.原文件"
TEMP_EXTRACT_OUTPUT_DIR = TEMP_EXTRACT_ROOT_DIR / "2.提取结果"

# 工作目录名称
SOURCE_DIR_NAME = "1.原文件"
TRANSLATION_PRE_DIR_NAME = "2.翻译前文件"
TRANSLATION_POST_DIR_NAME = "3.翻译后文件"
FINAL_DIR_NAME = "4.最终翻译文件"
REWRITE_DIR_NAME = "5.待回写文件"
META_DIR_NAME = "metadata"

DEPEND_MODULES = [
    "Native",
    "SandBoxCore",
    "Sandbox",
    "StoryMode",
    "CustomBattle",
    "BirthAndDeath",
]

DEFAULT_WHITELIST = [
    "name",
    "text",
    "short_name",
    "title",
    "ruler_title"
]

DEFAULT_ID_ATTRIBUTE_CANDIDATES = [
    "id",
    "ID",
    "Id"
]

DEFAULT_CONFIG = {
    "__comment": "主流程工作目录使用 presets 里的各自配置。翻译转移使用 transfer_settings。临时文本提取使用 temp_text_extract_settings。标准翻译xml输出始终固定为 <string id='...' text='...' />。",
    "language_name": "简体中文",
    "language_subtitle_extension": "zh-HANS",
    "language_supported_iso": "zh-HANS,zh,zho,chi,zh-cn,zh-sg",
    "submodule_id_default": "test_CNs",
    "submodule_name_default": "test_CNs",
    "submodule_version": "v1.0.0.0",
    "xslt_max_templates_per_file": 180,
    "transfer_settings": {
        "__comment": "额外模块“翻译转移”专用配置。",
        "id_attribute_candidates": [
            "id",
            "ID",
            "Id"
        ],
        "attribute_whitelist": [
            "name",
            "text",
            "short_name",
            "title",
            "ruler_title"
        ]
    },
    "temp_text_extract_settings": {
        "__comment": "额外模块“临时文本提取”专用配置。",
        "id_attribute_candidates": [
            "id",
            "ID",
            "Id"
        ],
        "attribute_whitelist": [
            "name",
            "text",
            "short_name",
            "title",
            "ruler_title"
        ]
    },
    "presets": [
        {
            "__comment": "普通XML 目录配置。",
            "folder_name": "1.普通XML",
            "type": "normal",
            "id_attribute_candidates": [
                "id",
                "ID",
                "Id"
            ],
            "attribute_whitelist": [
                "name",
                "text",
                "short_name",
                "title",
                "ruler_title"
            ]
        },
        {
            "__comment": "文化、随机人名XML 目录配置。",
            "folder_name": "2.文化、随机人名XML",
            "type": "culture_random_names",
            "id_attribute_candidates": [
                "id",
                "ID",
                "Id"
            ],
            "attribute_whitelist": [
                "name",
                "text",
                "short_name",
                "title",
                "ruler_title"
            ]
        }
    ]
}


def _deep_merge(default_value, user_value):
    if isinstance(default_value, dict) and isinstance(user_value, dict):
        merged = dict(default_value)
        for k, v in user_value.items():
            if k in merged:
                merged[k] = _deep_merge(merged[k], v)
            else:
                merged[k] = v
        return merged

    if isinstance(default_value, list) and isinstance(user_value, list):
        return user_value

    return user_value if user_value is not None else default_value


def _normalize_string_list(value, fallback):
    if not isinstance(value, list):
        return list(fallback)

    result = []
    seen = set()
    for item in value:
        s = str(item).strip()
        if not s or s in seen:
            continue
        seen.add(s)
        result.append(s)

    return result if result else list(fallback)


def normalize_config(cfg: dict) -> dict:
    if not isinstance(cfg, dict):
        cfg = {}

    merged = _deep_merge(DEFAULT_CONFIG, cfg)

    transfer_settings = merged.get("transfer_settings", {})
    if not isinstance(transfer_settings, dict):
        transfer_settings = {}
    transfer_settings["id_attribute_candidates"] = _normalize_string_list(
        transfer_settings.get("id_attribute_candidates"),
        DEFAULT_ID_ATTRIBUTE_CANDIDATES
    )
    transfer_settings["attribute_whitelist"] = _normalize_string_list(
        transfer_settings.get("attribute_whitelist"),
        DEFAULT_WHITELIST
    )
    if "__comment" not in transfer_settings:
        transfer_settings["__comment"] = "额外模块“翻译转移”专用配置。"
    merged["transfer_settings"] = transfer_settings

    temp_settings = merged.get("temp_text_extract_settings", {})
    if not isinstance(temp_settings, dict):
        temp_settings = {}
    temp_settings["id_attribute_candidates"] = _normalize_string_list(
        temp_settings.get("id_attribute_candidates"),
        DEFAULT_ID_ATTRIBUTE_CANDIDATES
    )
    temp_settings["attribute_whitelist"] = _normalize_string_list(
        temp_settings.get("attribute_whitelist"),
        DEFAULT_WHITELIST
    )
    if "__comment" not in temp_settings:
        temp_settings["__comment"] = "额外模块“临时文本提取”专用配置。"
    merged["temp_text_extract_settings"] = temp_settings

    presets = merged.get("presets", [])
    if not isinstance(presets, list):
        presets = []

    normalized_presets = []
    default_preset_map = {
        p["folder_name"]: p for p in DEFAULT_CONFIG["presets"]
    }

    for p in presets:
        if not isinstance(p, dict):
            continue

        folder_name = str(p.get("folder_name", "")).strip()
        if not folder_name:
            continue

        base = default_preset_map.get(folder_name, {
            "folder_name": folder_name,
            "type": "normal",
            "id_attribute_candidates": list(DEFAULT_ID_ATTRIBUTE_CANDIDATES),
            "attribute_whitelist": list(DEFAULT_WHITELIST),
        })

        normalized = _deep_merge(base, p)

        normalized["folder_name"] = folder_name
        normalized["type"] = str(normalized.get("type", "normal") or "normal").strip() or "normal"
        normalized["id_attribute_candidates"] = _normalize_string_list(
            normalized.get("id_attribute_candidates"),
            DEFAULT_ID_ATTRIBUTE_CANDIDATES
        )
        normalized["attribute_whitelist"] = _normalize_string_list(
            normalized.get("attribute_whitelist"),
            DEFAULT_WHITELIST
        )
        if "__comment" not in normalized:
            normalized["__comment"] = f"{folder_name} 目录配置。"
        normalized_presets.append(normalized)

    merged["presets"] = normalized_presets

    if "__comment" not in merged:
        merged["__comment"] = "主流程工作目录使用 presets 里的各自配置。翻译转移使用 transfer_settings。临时文本提取使用 temp_text_extract_settings。标准翻译xml输出始终固定为 <string id='...' text='...' />。"

    return merged


def ensure_config():
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(
            json.dumps(DEFAULT_CONFIG, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )


def load_config():
    ensure_config()
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        cfg = DEFAULT_CONFIG
    return normalize_config(cfg)


def save_config(cfg: dict):
    cfg = normalize_config(cfg)
    CONFIG_FILE.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def get_preset(folder_name: str):
    cfg = load_config()
    for preset in cfg.get("presets", []):
        if preset.get("folder_name") == folder_name:
            return preset
    return None


def get_preset_type(folder_name: str) -> str:
    preset = get_preset(folder_name)
    if not preset:
        return "normal"
    return preset.get("type", "normal")


def get_preset_whitelist(folder_name: str):
    preset = get_preset(folder_name)
    if not preset:
        return list(DEFAULT_WHITELIST)
    return _normalize_string_list(
        preset.get("attribute_whitelist"),
        DEFAULT_WHITELIST
    )


def get_preset_id_attribute_candidates(folder_name: str):
    preset = get_preset(folder_name)
    if not preset:
        return list(DEFAULT_ID_ATTRIBUTE_CANDIDATES)
    return _normalize_string_list(
        preset.get("id_attribute_candidates"),
        DEFAULT_ID_ATTRIBUTE_CANDIDATES
    )


def get_transfer_whitelist():
    cfg = load_config()
    return _normalize_string_list(
        cfg.get("transfer_settings", {}).get("attribute_whitelist"),
        DEFAULT_WHITELIST
    )


def get_transfer_id_attribute_candidates():
    cfg = load_config()
    return _normalize_string_list(
        cfg.get("transfer_settings", {}).get("id_attribute_candidates"),
        DEFAULT_ID_ATTRIBUTE_CANDIDATES
    )


def get_temp_extract_whitelist():
    cfg = load_config()
    return _normalize_string_list(
        cfg.get("temp_text_extract_settings", {}).get("attribute_whitelist"),
        DEFAULT_WHITELIST
    )


def get_temp_extract_id_attribute_candidates():
    cfg = load_config()
    return _normalize_string_list(
        cfg.get("temp_text_extract_settings", {}).get("id_attribute_candidates"),
        DEFAULT_ID_ATTRIBUTE_CANDIDATES
    )