from .config import (
    MOD_OUTPUT_DIR,
    TRANSFER_ROOT_DIR,
    TEMP_EXTRACT_ROOT_DIR,
)
from .xml_util import (
    discover_work_roots,
    get_pre_dir,
    get_post_dir,
    get_final_dir,
    get_source_dir,
    get_rewrite_dir,
    get_meta_dir,
    clean_dir_keep_root,
)
from .logger_util import AppLogger


class CleanerService:
    def __init__(self, logger: AppLogger):
        self.logger = logger

    def clear_source_files(self):
        self.logger.log("开始执行：删除原文件")

        for work_root in discover_work_roots():
            clean_dir_keep_root(get_source_dir(work_root))
            self.logger.log(f"已清空原文件：{work_root.name}/1.原文件")

        self.logger.log("删除原文件完成。")

    def clear_generated_files(self):
        self.logger.log("开始执行：删除其余生成文件")

        for work_root in discover_work_roots():
            clean_dir_keep_root(get_pre_dir(work_root))
            clean_dir_keep_root(get_post_dir(work_root))
            clean_dir_keep_root(get_final_dir(work_root))
            clean_dir_keep_root(get_rewrite_dir(work_root))
            clean_dir_keep_root(get_meta_dir(work_root))
            self.logger.log(
                f"已清空生成文件：{work_root.name}/2.翻译前文件, 3.翻译后文件, 4.最终翻译文件, 5.待回写文件（自动生成结果）, metadata"
            )

        clean_dir_keep_root(MOD_OUTPUT_DIR)
        self.logger.log("已清空：9.翻译MOD")

        clean_dir_keep_root(TRANSFER_ROOT_DIR)
        self.logger.log("已清空：额外模块：翻译转移")

        clean_dir_keep_root(TEMP_EXTRACT_ROOT_DIR)
        self.logger.log("已清空：额外模块：临时文本提取")

        self.logger.log("删除其余生成文件完成。")