from collections import defaultdict
import re
import xml.etree.ElementTree as ET

from .config import (
    TRANSFER_OLD_SOURCE_DIR,
    TRANSFER_OLD_TRANSLATED_DIR,
    TRANSFER_UPLOAD_DIR,
    BASE_ORIGINAL_DIR,
    BASE_CN_DIR,
    get_transfer_whitelist,
    get_transfer_id_attribute_candidates,
)
from .xml_util import (
    iter_xml_files,
    parse_translation_result_xml,
    write_translation_xml,
    ensure_dir,
    discover_work_roots,
    get_pre_dir,
    extract_entries_from_xml,
    find_object_id,
)
from .logger_util import AppLogger


_PREFIX_PATTERN = re.compile(r"^\{=[^}]*\}")


class TransferService:
    def __init__(self, logger: AppLogger):
        self.logger = logger

    def transfer(self, mode="id_text_strict"):
        self.logger.log(f"开始执行：翻译转移，模式={mode}")

        old_source_multi = self._load_all_translation_pairs_multi(TRANSFER_OLD_SOURCE_DIR, "旧翻译前文件")
        old_translated_multi = self._load_all_translation_pairs_multi(TRANSFER_OLD_TRANSLATED_DIR, "旧翻译后文件")

        if not old_source_multi:
            self.logger.log("旧翻译前文件没有可用内容。")
            return

        if not old_translated_multi:
            self.logger.log("旧翻译后文件没有可用内容。")
            return

        base_original_map = {}
        base_cn_map = {}
        if mode == "mod_and_base_text":
            base_original_map = self._load_base_pairs(BASE_ORIGINAL_DIR, "本体原文XML")
            base_cn_map = self._load_base_pairs(BASE_CN_DIR, "本体汉化XML")
            self.logger.log(f"本体原文XML扫描完成：字符串 {len(base_original_map)} 条")
            self.logger.log(f"本体汉化XML扫描完成：字符串 {len(base_cn_map)} 条")

        ensure_dir(TRANSFER_UPLOAD_DIR)
        roots = discover_work_roots()

        total_out = 0

        if mode == "id_text_strict":
            total_out = self._transfer_by_id_and_text(roots, old_source_multi, old_translated_multi)
        elif mode == "mod_text":
            total_out = self._transfer_by_text_only(
                roots=roots,
                old_source_multi=old_source_multi,
                old_translated_multi=old_translated_multi,
                base_original_map=None,
                base_cn_map=None
            )
        elif mode == "mod_and_base_text":
            total_out = self._transfer_by_text_only(
                roots=roots,
                old_source_multi=old_source_multi,
                old_translated_multi=old_translated_multi,
                base_original_map=base_original_map,
                base_cn_map=base_cn_map
            )
        else:
            self.logger.log(f"未知转移模式：{mode}")
            return

        self.logger.log(f"翻译转移完成，共生成 {total_out} 个文件。")

    def _normalize_compare_text(self, text):
        text = "" if text is None else str(text).strip()

        while True:
            new_text = _PREFIX_PATTERN.sub("", text, count=1).strip()
            if new_text == text:
                break
            text = new_text

        return text

    def _transfer_by_id_and_text(self, roots, old_source_multi, old_translated_multi):
        total_out = 0
        matched_count = 0

        for work_root in roots:
            pre_dir = get_pre_dir(work_root)
            if not pre_dir.exists():
                continue

            out_dir = TRANSFER_UPLOAD_DIR / work_root.name
            ensure_dir(out_dir)

            for xml_path in iter_xml_files(pre_dir):
                new_map = parse_translation_result_xml(xml_path)
                output_items = []

                for sid, source_text in new_map.items():
                    old_source_texts = old_source_multi.get(sid, [])
                    old_translated_texts = old_translated_multi.get(sid, [])

                    if not old_source_texts:
                        continue
                    if not old_translated_texts:
                        continue

                    new_norm = self._normalize_compare_text(source_text)

                    matched_source = False
                    for old_source_text in old_source_texts:
                        old_norm = self._normalize_compare_text(old_source_text)
                        if old_norm == new_norm:
                            matched_source = True
                            break

                    if not matched_source:
                        continue

                    chosen_translation = old_translated_texts[-1]
                    output_items.append((sid, chosen_translation))
                    matched_count += 1

                if output_items:
                    out_path = out_dir / xml_path.name
                    write_translation_xml(out_path, output_items)
                    total_out += 1
                    self.logger.log(
                        f"已转移（ID + MOD原文严格对齐）：{work_root.name}/{xml_path.name}，共 {len(output_items)} 条"
                    )

        self.logger.log(f"模式1完成：成功匹配 {matched_count} 条。")
        return total_out

    def _transfer_by_text_only(
        self,
        roots,
        old_source_multi,
        old_translated_multi,
        base_original_map=None,
        base_cn_map=None
    ):
        text_to_translation = {}

        # 1. 先加入旧MOD：旧原文 -> 旧译文
        for sid, translated_list in old_translated_multi.items():
            if not translated_list:
                continue

            chosen_translation = translated_list[-1]

            for old_source_text in old_source_multi.get(sid, []):
                normalized = self._normalize_compare_text(old_source_text)
                if normalized:
                    text_to_translation[normalized] = chosen_translation

        # 2. 模式3再加入本体：本体原文 -> 本体汉化
        if base_original_map and base_cn_map:
            aligned_count = 0
            for sid, original_text in base_original_map.items():
                translated_text = base_cn_map.get(sid)
                if translated_text is None:
                    continue

                normalized = self._normalize_compare_text(original_text)
                if not normalized:
                    continue

                text_to_translation[normalized] = translated_text
                aligned_count += 1

            self.logger.log(f"本体原文和本体汉化按ID对齐成功：{aligned_count} 条")

        mode_label = "MOD原文对齐"
        if base_original_map and base_cn_map:
            mode_label = "MOD原文和本体原文对齐"

        self.logger.log(f"{mode_label}：共有 {len(text_to_translation)} 条原文建立映射。")

        total_out = 0
        matched_count = 0

        for work_root in roots:
            pre_dir = get_pre_dir(work_root)
            if not pre_dir.exists():
                continue

            out_dir = TRANSFER_UPLOAD_DIR / work_root.name
            ensure_dir(out_dir)

            for xml_path in iter_xml_files(pre_dir):
                new_map = parse_translation_result_xml(xml_path)
                output_items = []

                for sid, source_text in new_map.items():
                    normalized_text = self._normalize_compare_text(source_text)
                    translated_text = text_to_translation.get(normalized_text)
                    if translated_text is None:
                        continue
                    output_items.append((sid, translated_text))
                    matched_count += 1

                if output_items:
                    out_path = out_dir / xml_path.name
                    write_translation_xml(out_path, output_items)
                    total_out += 1
                    self.logger.log(f"已转移（{mode_label}）：{work_root.name}/{xml_path.name}，共 {len(output_items)} 条")

        self.logger.log(f"{mode_label}完成：成功匹配 {matched_count} 条。")
        return total_out

    def _load_all_translation_pairs_multi(self, folder, label):
        result = defaultdict(list)
        if not folder.exists():
            self.logger.log(f"{label}目录不存在：{folder}")
            return {}

        count = 0
        total_strings = 0

        for xml_path in iter_xml_files(folder):
            try:
                data = parse_translation_result_xml(xml_path)
            except Exception:
                try:
                    data = self._try_scan_any_string_xml(xml_path)
                except Exception as e:
                    self.logger.log(f"{label}读取失败：{xml_path.name} / {e}")
                    continue

            for sid, text in data.items():
                result[sid].append(text)
                total_strings += 1

            count += 1

        self.logger.log(f"{label}扫描完成：文件 {count} 个，字符串 {total_strings} 条，去重后ID {len(result)} 个")
        return dict(result)

    def _load_base_pairs(self, folder, label):
        whitelist = get_transfer_whitelist()
        id_candidates = get_transfer_id_attribute_candidates()

        result = {}
        if not folder.exists():
            self.logger.log(f"{label}目录不存在：{folder}")
            return result

        file_count = 0

        for xml_path in iter_xml_files(folder):
            try:
                entries = extract_entries_from_xml(
                    xml_path=xml_path,
                    source_folder_name=label,
                    output_stem=xml_path.stem,
                    whitelist=whitelist,
                    id_attribute_candidates=id_candidates,
                )
                for e in entries:
                    result[e["string_id"]] = e["text"]
                file_count += 1
            except Exception:
                try:
                    data = self._try_scan_any_string_xml(xml_path)
                    result.update(data)
                    file_count += 1
                except Exception as e:
                    self.logger.log(f"{label}读取失败：{xml_path.name} / {e}")

        self.logger.log(f"{label}读取完成：文件 {file_count} 个，字符串 {len(result)} 条")
        return result

    def _try_scan_any_string_xml(self, xml_path):
        result = {}
        id_candidates = get_transfer_id_attribute_candidates()
        tree = ET.parse(xml_path)
        root = tree.getroot()
        for elem in root.iter():
            if not isinstance(elem.tag, str):
                continue
            tag = elem.tag
            if "}" in tag:
                tag = tag.split("}", 1)[1]
            if tag == "string":
                sid = find_object_id(elem, id_candidates)
                text = elem.attrib.get("text", "").strip()
                if sid:
                    result[sid] = text
        return result