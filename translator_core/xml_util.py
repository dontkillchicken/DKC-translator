import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape
from collections import defaultdict
from typing import Optional, Tuple, List, Dict

from .config import (
    PROJECT_ROOT,
    BASE_ORIGINAL_DIR,
    SOURCE_DIR_NAME,
    TRANSLATION_PRE_DIR_NAME,
    TRANSLATION_POST_DIR_NAME,
    FINAL_DIR_NAME,
    REWRITE_DIR_NAME,
    META_DIR_NAME,
    load_config,
)


def strip_ns(tag: str) -> str:
    if not isinstance(tag, str):
        return ""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def parse_xml(xml_path: Path) -> ET.ElementTree:
    try:
        return ET.parse(xml_path)
    except ET.ParseError as e:
        line, col = getattr(e, "position", (None, None))
        if line is not None and col is not None:
            raise ET.ParseError(f"{xml_path.name}: line {line}, column {col}: {e}") from e
        raise ET.ParseError(f"{xml_path.name}: {e}") from e


def parse_attr_value(raw_value: str) -> Tuple[Optional[str], str]:
    raw_value = (raw_value or "").strip()
    if raw_value.startswith("{="):
        end = raw_value.find("}")
        if end != -1:
            key = raw_value[2:end]
            text = raw_value[end + 1:]
            key = key.strip()
            text = text.strip()
            return (key if key else None), text
    return None, raw_value.strip()


def ensure_dir(path: Path):
    path.mkdir(parents=True, exist_ok=True)


def clear_dir(path: Path):
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
    path.mkdir(parents=True, exist_ok=True)


def clean_dir_keep_root(path: Path):
    if not path.exists():
        path.mkdir(parents=True, exist_ok=True)
        return
    for child in path.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink()
            except FileNotFoundError:
                pass


def discover_work_roots() -> List[Path]:
    cfg = load_config()
    roots = []
    for preset in cfg.get("presets", []):
        folder_name = str(preset.get("folder_name", "")).strip()
        if not folder_name:
            continue
        roots.append(PROJECT_ROOT / folder_name)
    return roots


def get_source_dir(work_root: Path) -> Path:
    return work_root / SOURCE_DIR_NAME


def get_pre_dir(work_root: Path) -> Path:
    return work_root / TRANSLATION_PRE_DIR_NAME


def get_post_dir(work_root: Path) -> Path:
    return work_root / TRANSLATION_POST_DIR_NAME


def get_final_dir(work_root: Path) -> Path:
    return work_root / FINAL_DIR_NAME


def get_rewrite_dir(work_root: Path) -> Path:
    return work_root / REWRITE_DIR_NAME


def get_meta_dir(work_root: Path) -> Path:
    return work_root / META_DIR_NAME


def safe_output_stem(source_file: Path, used_names: set) -> str:
    stem = source_file.stem.strip() or "unnamed"
    key = stem.lower()
    if key not in used_names:
        used_names.add(key)
        return stem

    index = 2
    while f"{key}__{index}" in used_names:
        index += 1

    final_name = f"{stem}__{index}"
    used_names.add(final_name.lower())
    return final_name


def iter_xml_files(folder: Path):
    if not folder.exists():
        return []
    return [p for p in sorted(folder.rglob("*.xml"), key=lambda x: str(x)) if p.is_file()]


def find_object_id_with_attr(elem, id_attribute_candidates) -> Tuple[Optional[str], Optional[str]]:
    for attr_name in id_attribute_candidates:
        val = elem.attrib.get(attr_name, "")
        if val is None:
            continue
        val = str(val).strip()
        if val:
            return attr_name, val
    return None, None


def find_object_id(elem, id_attribute_candidates) -> str:
    _attr_name, obj_id = find_object_id_with_attr(elem, id_attribute_candidates)
    return obj_id or ""


def build_string_id(obj_id: str, attr_name: str) -> str:
    if attr_name == "name":
        return obj_id
    return f"{obj_id}_{attr_name}"


def build_parent_map(root) -> Dict[ET.Element, ET.Element]:
    parent_map = {}
    for parent in root.iter():
        for child in list(parent):
            parent_map[child] = parent
    return parent_map


def find_nearest_object_owner(elem, parent_map, id_attribute_candidates):
    current = elem
    while current is not None:
        attr_name, obj_id = find_object_id_with_attr(current, id_attribute_candidates)
        if obj_id:
            return current, attr_name or "id", obj_id
        current = parent_map.get(current)
    return None, None, None


def extract_entries_from_xml(
    xml_path: Path,
    source_folder_name: str,
    output_stem: str,
    whitelist: list,
    id_attribute_candidates: list,
):
    result = []
    tree = parse_xml(xml_path)
    root = tree.getroot()
    root_tag = strip_ns(root.tag)
    parent_map = build_parent_map(root)

    whitelist_set = {str(x).strip() for x in whitelist if str(x).strip()}

    for elem in root.iter():
        if not isinstance(elem.tag, str):
            continue

        owner_elem, obj_id_attr_name, obj_id = find_nearest_object_owner(
            elem, parent_map, id_attribute_candidates
        )
        if not obj_id:
            continue

        element_tag = strip_ns(elem.tag)
        owner_element_tag = strip_ns(owner_elem.tag) if owner_elem is not None else element_tag

        # 1. 属性提取
        for attr_name in whitelist:
            if attr_name not in elem.attrib:
                continue

            raw_val = str(elem.attrib.get(attr_name, "")).strip()
            if not raw_val:
                continue

            key, text = parse_attr_value(raw_val)
            text = text.strip()
            if not text:
                continue

            string_id = build_string_id(obj_id, attr_name)
            result.append(
                {
                    "record_type": "attr",
                    "source_folder": source_folder_name,
                    "source_file": xml_path,
                    "output_stem": output_stem,
                    "root_tag": root_tag,
                    "element_tag": element_tag,
                    "owner_element_tag": owner_element_tag,
                    "obj_id": obj_id,
                    "obj_id_attr_name": obj_id_attr_name or "id",
                    "attr_name": attr_name,
                    "string_id": string_id,
                    "key": key,
                    "text": text,
                    "raw_attr_value": raw_val,
                }
            )

        # 2. 元素中间文本提取
        raw_text = (elem.text or "").strip()
        if raw_text:
            key, text = parse_attr_value(raw_text)
            text = text.strip()

            should_extract_text_node = False

            # 有 key 的文本节点直接提取
            if key and text:
                should_extract_text_node = True
            # 没有 key 时，仅在标签名本身就在白名单里时提取
            elif element_tag in whitelist_set and text:
                should_extract_text_node = True

            if should_extract_text_node:
                string_id = build_string_id(obj_id, element_tag)
                result.append(
                    {
                        "record_type": "text_node",
                        "source_folder": source_folder_name,
                        "source_file": xml_path,
                        "output_stem": output_stem,
                        "root_tag": root_tag,
                        "element_tag": element_tag,
                        "owner_element_tag": owner_element_tag,
                        "obj_id": obj_id,
                        "obj_id_attr_name": obj_id_attr_name or "id",
                        "attr_name": element_tag,
                        "string_id": string_id,
                        "key": key,
                        "text": text,
                        "raw_attr_value": raw_text,
                    }
                )

    return result


def build_base_key_text_map(whitelist: list, id_attribute_candidates: list) -> Dict[str, set]:
    result = defaultdict(set)
    if not BASE_ORIGINAL_DIR.exists():
        return result

    whitelist_set = {str(x).strip() for x in whitelist if str(x).strip()}

    for xml_path in sorted(BASE_ORIGINAL_DIR.rglob("*.xml"), key=lambda x: str(x)):
        try:
            tree = parse_xml(xml_path)
            root = tree.getroot()

            for elem in root.iter():
                if not isinstance(elem.tag, str):
                    continue

                tag = strip_ns(elem.tag)

                if tag == "string":
                    sid = find_object_id(elem, id_attribute_candidates)
                    text = str(elem.attrib.get("text", "")).strip()
                    if sid and text:
                        result[sid].add(text)

                for attr_name in whitelist:
                    if attr_name in elem.attrib:
                        key, text = parse_attr_value(str(elem.attrib.get(attr_name, "")))
                        if key and text:
                            result[key].add(text)

                raw_text = (elem.text or "").strip()
                if raw_text:
                    key, text = parse_attr_value(raw_text)
                    if key and text:
                        result[key].add(text)
                    elif tag in whitelist_set and text:
                        result[tag].add(text)

        except Exception:
            continue

    return result


def escape_xml_attr(value: str) -> str:
    return escape("" if value is None else str(value), {'"': '&quot;'})


def write_translation_xml(output_path: Path, items: List[tuple], language_name: str = "简体中文"):
    ensure_dir(output_path.parent)
    unique = []
    seen = set()

    for sid, text in items:
        sid = "" if sid is None else str(sid).strip()
        text = "" if text is None else str(text)
        if not sid or sid in seen:
            continue
        seen.add(sid)
        unique.append((sid, text))

    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<base xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" type="string">',
        '    <tags>',
        f'        <tag language="{escape_xml_attr(language_name)}" />',
        '    </tags>',
        '    <strings>',
    ]
    for item_id, text in unique:
        lines.append(
            f'        <string id="{escape_xml_attr(item_id)}" text="{escape_xml_attr(text)}" />'
        )
    lines.extend([
        '    </strings>',
        '</base>'
    ])
    output_path.write_text("\n".join(lines), encoding="utf-8")


def save_id_metadata(meta_path: Path, metas: List[dict]):
    ensure_dir(meta_path.parent)
    meta_path.write_text(json.dumps(metas, ensure_ascii=False, indent=2), encoding="utf-8")


def load_id_metadata(meta_path: Path):
    if not meta_path.exists():
        return []
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def parse_translation_result_xml(xml_path: Path) -> Dict[str, str]:
    result = {}
    tree = parse_xml(xml_path)
    root = tree.getroot()

    root_tag = strip_ns(root.tag)

    if root_tag == "base":
        strings_node = root.find("strings")
        if strings_node is not None:
            for elem in strings_node.findall("string"):
                sid = str(elem.attrib.get("id", "")).strip()
                text = elem.attrib.get("text", "")
                text = "" if text is None else str(text)
                if sid:
                    result[sid] = text
            return result

    for elem in root.iter():
        if not isinstance(elem.tag, str):
            continue
        if strip_ns(elem.tag) != "string":
            continue

        sid = str(elem.attrib.get("id", "")).strip()
        if not sid:
            sid = str(elem.attrib.get("ID", "")).strip()

        text = elem.attrib.get("text")
        if text is None:
            text = elem.text or ""
        text = str(text)

        if sid:
            result[sid] = text

    return result


def copy_file(src: Path, dst: Path):
    ensure_dir(dst.parent)
    shutil.copy2(src, dst)