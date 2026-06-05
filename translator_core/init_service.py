from .config import (
    PROJECT_ROOT,
    SOURCE_DIR_NAME,
    TRANSLATION_PRE_DIR_NAME,
    TRANSLATION_POST_DIR_NAME,
    FINAL_DIR_NAME,
    REWRITE_DIR_NAME,
    META_DIR_NAME,
    BASE_ORIGINAL_DIR,
    BASE_CN_DIR,
    MOD_OUTPUT_DIR,
    TRANSFER_ROOT_DIR,
    TRANSFER_OLD_SOURCE_DIR,
    TRANSFER_OLD_TRANSLATED_DIR,
    TRANSFER_UPLOAD_DIR,
    TEMP_EXTRACT_ROOT_DIR,
    TEMP_EXTRACT_SOURCE_DIR,
    TEMP_EXTRACT_OUTPUT_DIR,
    load_config,
    save_config,
    DEFAULT_CONFIG,
)
from .xml_util import clean_dir_keep_root
from .logger_util import AppLogger


class InitService:
    def __init__(self, logger: AppLogger):
        self.logger = logger

    def reset_all(self):
        self.logger.log("开始执行：全部重置成初始状态")

        save_config(DEFAULT_CONFIG)
        self.logger.log("已重置 translator_config.json 为默认配置")

        cfg = load_config()

        BASE_ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
        BASE_CN_DIR.mkdir(parents=True, exist_ok=True)
        MOD_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        TRANSFER_ROOT_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_OLD_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_OLD_TRANSLATED_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        TEMP_EXTRACT_ROOT_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_EXTRACT_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_EXTRACT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        clean_dir_keep_root(MOD_OUTPUT_DIR)
        clean_dir_keep_root(TRANSFER_ROOT_DIR)
        clean_dir_keep_root(TEMP_EXTRACT_ROOT_DIR)

        TRANSFER_OLD_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_OLD_TRANSLATED_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        TEMP_EXTRACT_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_EXTRACT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        for preset in cfg.get("presets", []):
            folder = PROJECT_ROOT / preset["folder_name"]
            folder.mkdir(parents=True, exist_ok=True)

            src = folder / SOURCE_DIR_NAME
            pre = folder / TRANSLATION_PRE_DIR_NAME
            post = folder / TRANSLATION_POST_DIR_NAME
            final = folder / FINAL_DIR_NAME
            rewrite = folder / REWRITE_DIR_NAME
            meta = folder / META_DIR_NAME

            src.mkdir(parents=True, exist_ok=True)
            pre.mkdir(parents=True, exist_ok=True)
            post.mkdir(parents=True, exist_ok=True)
            final.mkdir(parents=True, exist_ok=True)
            rewrite.mkdir(parents=True, exist_ok=True)
            meta.mkdir(parents=True, exist_ok=True)

            clean_dir_keep_root(src)
            clean_dir_keep_root(pre)
            clean_dir_keep_root(post)
            clean_dir_keep_root(final)
            clean_dir_keep_root(rewrite)
            clean_dir_keep_root(meta)

            self.logger.log(f"已重置目录：{preset['folder_name']}")

        self.logger.log("全部重置完成。")

    def patch_json_rules(self):
        self.logger.log("开始执行：补全json文件的新规则")

        cfg = load_config()
        save_config(cfg)
        self.logger.log("已补全并规范化 translator_config.json")

        BASE_ORIGINAL_DIR.mkdir(parents=True, exist_ok=True)
        BASE_CN_DIR.mkdir(parents=True, exist_ok=True)
        MOD_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        TRANSFER_ROOT_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_OLD_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_OLD_TRANSLATED_DIR.mkdir(parents=True, exist_ok=True)
        TRANSFER_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        TEMP_EXTRACT_ROOT_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_EXTRACT_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_EXTRACT_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        for preset in cfg.get("presets", []):
            folder = PROJECT_ROOT / preset["folder_name"]
            folder.mkdir(parents=True, exist_ok=True)
            (folder / SOURCE_DIR_NAME).mkdir(parents=True, exist_ok=True)
            (folder / TRANSLATION_PRE_DIR_NAME).mkdir(parents=True, exist_ok=True)
            (folder / TRANSLATION_POST_DIR_NAME).mkdir(parents=True, exist_ok=True)
            (folder / FINAL_DIR_NAME).mkdir(parents=True, exist_ok=True)
            (folder / REWRITE_DIR_NAME).mkdir(parents=True, exist_ok=True)
            (folder / META_DIR_NAME).mkdir(parents=True, exist_ok=True)
            self.logger.log(f"已补齐目录：{preset['folder_name']}")

        self.logger.log("补全json文件的新规则完成。")