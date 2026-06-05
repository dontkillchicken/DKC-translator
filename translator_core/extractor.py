from collections import defaultdict

from .config import (
    load_config,
    get_preset_type,
    get_preset_whitelist,
    get_preset_id_attribute_candidates,
)
from .xml_util import (
    discover_work_roots,
    get_source_dir,
    get_pre_dir,
    get_post_dir,
    get_meta_dir,
    clear_dir,
    ensure_dir,
    iter_xml_files,
    safe_output_stem,
    extract_entries_from_xml,
    build_base_key_text_map,
    write_translation_xml,
    save_id_metadata,
)
from .logger_util import AppLogger
from .culture_random_names import CultureRandomNamesService


class ExtractorService:
    def __init__(self, logger: AppLogger):
        self.logger = logger
        self.cfg = load_config()

    def extract_smart_key_and_id(self):
        self.logger.log("开始执行：提取key和id（智能排除冲突key）")
        roots = discover_work_roots()
        if not roots:
            self.logger.log("未发现 1. 到 8. 开头的工作目录。")
            return

        for work_root in roots:
            preset_type = get_preset_type(work_root.name)
            whitelist = get_preset_whitelist(work_root.name)
            id_candidates = get_preset_id_attribute_candidates(work_root.name)

            if preset_type == "culture_random_names":
                self._process_culture_random_names_smart(work_root, whitelist, id_candidates)
            else:
                self._process_normal_smart(work_root, whitelist, id_candidates)

        self.logger.log("提取完成。")

    def extract_all_id(self):
        self.logger.log("开始执行：全部提取id")
        roots = discover_work_roots()
        if not roots:
            self.logger.log("未发现 1. 到 8. 开头的工作目录。")
            return

        for work_root in roots:
            preset_type = get_preset_type(work_root.name)
            whitelist = get_preset_whitelist(work_root.name)
            id_candidates = get_preset_id_attribute_candidates(work_root.name)

            if preset_type == "culture_random_names":
                self._process_culture_random_names_all_id(work_root, whitelist, id_candidates)
            else:
                self._process_normal_all_id(work_root, whitelist, id_candidates)

        self.logger.log("全部提取id完成。")

    def _scan_root_entries(self, work_root, whitelist, id_candidates):
        source_dir = get_source_dir(work_root)
        if not source_dir.exists():
            self.logger.log(f"{work_root.name} 缺少目录：{source_dir.name}")
            return {}

        used_names = set()
        file_entries = {}
        for xml_path in iter_xml_files(source_dir):
            try:
                output_stem = safe_output_stem(xml_path, used_names)
                entries = extract_entries_from_xml(
                    xml_path=xml_path,
                    source_folder_name=work_root.name,
                    output_stem=output_stem,
                    whitelist=whitelist,
                    id_attribute_candidates=id_candidates,
                )
                file_entries[xml_path] = {
                    "output_stem": output_stem,
                    "entries": entries
                }
                self.logger.log(f"{work_root.name} / {xml_path.name} 提取到 {len(entries)} 条")
            except Exception as e:
                self.logger.log(f"{work_root.name} / {xml_path.name} 解析失败：{e}")
        return file_entries

    def _build_meta_record(self, e: dict) -> dict:
        return {
            "record_type": e.get("record_type", "attr"),
            "root_tag": e["root_tag"],
            "element_tag": e["element_tag"],
            "owner_element_tag": e.get("owner_element_tag", e["element_tag"]),
            "obj_id": e["obj_id"],
            "obj_id_attr_name": e["obj_id_attr_name"],
            "attr_name": e["attr_name"],
            "string_id": e["string_id"],
        }

    def _process_normal_smart(self, work_root, whitelist, id_candidates):
        self.logger.log(f"处理目录：{work_root.name}（普通XML）")
        pre_dir = get_pre_dir(work_root)
        meta_dir = get_meta_dir(work_root)
        clear_dir(pre_dir)
        ensure_dir(meta_dir)

        file_entries = self._scan_root_entries(work_root, whitelist, id_candidates)
        base_key_map = build_base_key_text_map(whitelist, id_candidates)

        all_entries = []
        for info in file_entries.values():
            all_entries.extend(info["entries"])

        key_groups = defaultdict(list)
        for e in all_entries:
            if e["key"]:
                key_groups[e["key"]].append(e)

        key_decision = {}
        for key, entries in key_groups.items():
            mod_texts = {e["text"] for e in entries}
            base_texts = base_key_map.get(key, set())
            repeated = len(entries) > 1

            if base_texts:
                if len(mod_texts) == 1 and mod_texts.issubset(base_texts):
                    key_decision[key] = "ignore"
                    self.logger.log(f"[忽略] key={key}，与本体重复且文本相同")
                else:
                    key_decision[key] = "id"
                    self.logger.log(f"[转id] key={key}，与本体重复但文本不同，或存在冲突")
            else:
                if repeated:
                    if len(mod_texts) == 1:
                        key_decision[key] = "key"
                        self.logger.log(f"[保留key] key={key}，1-8中重复但文本相同")
                    else:
                        key_decision[key] = "id"
                        self.logger.log(f"[转id] key={key}，1-8中重复且文本不同")
                else:
                    key_decision[key] = "key"

        for xml_path, info in file_entries.items():
            output_stem = info["output_stem"]
            entries = info["entries"]

            key_items = []
            id_items = []
            id_metas = []

            for e in entries:
                meta_record = self._build_meta_record(e)

                if e["key"]:
                    decision = key_decision.get(e["key"], "key")
                    if decision == "ignore":
                        continue
                    elif decision == "key":
                        key_items.append((e["key"], e["text"]))
                    else:
                        id_items.append((e["string_id"], e["text"]))
                        id_metas.append(meta_record)
                else:
                    id_items.append((e["string_id"], e["text"]))
                    id_metas.append(meta_record)

            if key_items:
                write_translation_xml(pre_dir / f"{output_stem}_key.xml", key_items)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{output_stem}_key.xml 共 {len(key_items)} 条")

            if id_items:
                write_translation_xml(pre_dir / f"{output_stem}_id.xml", id_items)
                save_id_metadata(meta_dir / f"{output_stem}_id.json", id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{output_stem}_id.xml 共 {len(id_items)} 条")

    def _process_normal_all_id(self, work_root, whitelist, id_candidates):
        self.logger.log(f"处理目录：{work_root.name}（普通XML）")
        pre_dir = get_pre_dir(work_root)
        meta_dir = get_meta_dir(work_root)
        clear_dir(pre_dir)
        ensure_dir(meta_dir)

        file_entries = self._scan_root_entries(work_root, whitelist, id_candidates)

        for xml_path, info in file_entries.items():
            output_stem = info["output_stem"]
            entries = info["entries"]

            id_items = []
            id_metas = []

            for e in entries:
                id_items.append((e["string_id"], e["text"]))
                id_metas.append(self._build_meta_record(e))

            if id_items:
                write_translation_xml(pre_dir / f"{output_stem}_id.xml", id_items)
                save_id_metadata(meta_dir / f"{output_stem}_id.json", id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{output_stem}_id.xml 共 {len(id_items)} 条")

    def _process_culture_random_names_smart(self, work_root, whitelist, id_candidates):
        self.logger.log(f"处理目录：{work_root.name}（文化、随机人名XML）")
        pre_dir = get_pre_dir(work_root)
        post_dir = get_post_dir(work_root)
        meta_dir = get_meta_dir(work_root)
        clear_dir(pre_dir)
        ensure_dir(post_dir)
        ensure_dir(meta_dir)

        used_names = set()
        file_entries = {}
        source_dir = get_source_dir(work_root)
        for xml_path in iter_xml_files(source_dir):
            output_stem = safe_output_stem(xml_path, used_names)
            file_entries[xml_path] = {"output_stem": output_stem}

        CultureRandomNamesService(self.logger, whitelist, id_candidates).process_smart(
            work_root, pre_dir, post_dir, meta_dir, file_entries
        )

    def _process_culture_random_names_all_id(self, work_root, whitelist, id_candidates):
        self.logger.log(f"处理目录：{work_root.name}（文化、随机人名XML）")
        pre_dir = get_pre_dir(work_root)
        meta_dir = get_meta_dir(work_root)
        clear_dir(pre_dir)
        ensure_dir(meta_dir)

        used_names = set()
        file_entries = {}
        source_dir = get_source_dir(work_root)
        for xml_path in iter_xml_files(source_dir):
            output_stem = safe_output_stem(xml_path, used_names)
            file_entries[xml_path] = {"output_stem": output_stem}

        CultureRandomNamesService(self.logger, whitelist, id_candidates).process_all_id(
            work_root, pre_dir, meta_dir, file_entries
        )