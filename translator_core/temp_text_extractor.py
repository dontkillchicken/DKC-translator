from .config import (
    TEMP_EXTRACT_SOURCE_DIR,
    TEMP_EXTRACT_OUTPUT_DIR,
    get_temp_extract_whitelist,
    get_temp_extract_id_attribute_candidates,
)
from .xml_util import (
    clear_dir,
    ensure_dir,
    iter_xml_files,
    safe_output_stem,
    extract_entries_from_xml,
    write_translation_xml,
)
from .logger_util import AppLogger


class TempTextExtractorService:
    def __init__(self, logger: AppLogger):
        self.logger = logger

    def extract(self):
        self.logger.log("开始执行：额外模块-临时文本提取")

        ensure_dir(TEMP_EXTRACT_SOURCE_DIR)
        clear_dir(TEMP_EXTRACT_OUTPUT_DIR)

        whitelist = get_temp_extract_whitelist()
        id_candidates = get_temp_extract_id_attribute_candidates()
        used_names = set()
        file_count = 0

        for xml_path in iter_xml_files(TEMP_EXTRACT_SOURCE_DIR):
            try:
                output_stem = safe_output_stem(xml_path, used_names)
                entries = extract_entries_from_xml(
                    xml_path=xml_path,
                    source_folder_name="额外模块：临时文本提取",
                    output_stem=output_stem,
                    whitelist=whitelist,
                    id_attribute_candidates=id_candidates,
                )

                items = [(e["string_id"], e["text"]) for e in entries]
                if items:
                    out_path = TEMP_EXTRACT_OUTPUT_DIR / f"{output_stem}.xml"
                    write_translation_xml(out_path, items)
                    file_count += 1
                    self.logger.log(f"已提取：{xml_path.name} -> {out_path.name}，共 {len(items)} 条")
                else:
                    self.logger.log(f"跳过：{xml_path.name}，未提取到可用文本")
            except Exception as e:
                self.logger.log(f"提取失败：{xml_path.name} / {e}")

        self.logger.log(f"临时文本提取完成，共生成 {file_count} 个文件。")