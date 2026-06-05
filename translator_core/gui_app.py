import os
import tkinter as tk
from tkinter import messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText
import threading

from .extractor import ExtractorService
from .mod_builder import ModBuilderService
from .transfer import TransferService
from .cleaner import CleanerService
from .init_service import InitService
from .temp_text_extractor import TempTextExtractorService
from .logger_util import AppLogger
from .tutorial_text import TUTORIAL_TEXT
from .config import load_config, LOG_FILE, PROJECT_ROOT


def run_app():
    cfg = load_config()

    root = tk.Tk()
    root.title("霸主翻译助手")
    root.geometry("1000x760")
    root.minsize(1000, 760)

    top_frame = tk.Frame(root)
    top_frame.pack(fill="x", padx=10, pady=10)

    title = tk.Label(top_frame, text="霸主翻译助手", font=("微软雅黑", 16, "bold"))
    title.pack(anchor="w")

    info = tk.Label(
        top_frame,
        text="当前预设目录：" + " / ".join([p["folder_name"] for p in cfg.get("presets", [])]),
        font=("微软雅黑", 10)
    )
    info.pack(anchor="w", pady=(4, 0))

    btn_frame = tk.Frame(root)
    btn_frame.pack(fill="x", padx=10, pady=5)

    log_box = ScrolledText(root, font=("Consolas", 10))
    log_box.pack(fill="both", expand=True, padx=10, pady=10)

    current_logger = {"obj": None}

    def append_log(text):
        log_box.insert(tk.END, text + "\n")
        log_box.see(tk.END)
        root.update_idletasks()

    def run_in_thread(target_func):
        def runner():
            logger = AppLogger(callback=append_log)
            current_logger["obj"] = logger
            try:
                target_func(logger)
            except Exception as e:
                logger.log(f"发生错误：{e}")
                messagebox.showerror("错误", str(e))
            finally:
                logger.save()

        threading.Thread(target=runner, daemon=True).start()

    def action_open_tutorial():
        tutorial_path = PROJECT_ROOT / "使用教程.txt"
        try:
            tutorial_path.write_text(TUTORIAL_TEXT, encoding="utf-8")
            os.startfile(str(tutorial_path))
        except Exception as e:
            messagebox.showerror("错误", f"打开教程失败：{e}")

    def action_reset_all():
        ok = messagebox.askyesno("确认", "确定要全部重置成初始状态吗？\n会重置配置并清空工作目录内容。")
        if not ok:
            return

        log_box.delete("1.0", tk.END)
        LOG_FILE.write_text("", encoding="utf-8")

        def job(logger):
            InitService(logger).reset_all()
            messagebox.showinfo("完成", "已完成：全部重置成初始状态")
        run_in_thread(job)

    def action_patch_json():
        def job(logger):
            InitService(logger).patch_json_rules()
            messagebox.showinfo("完成", "已完成：补全json文件的新规则")
        run_in_thread(job)

    def action_extract_smart():
        def job(logger):
            ExtractorService(logger).extract_smart_key_and_id()
            messagebox.showinfo("完成", "已完成：提取key和id（智能排除冲突key）")
        run_in_thread(job)

    def action_extract_all_id():
        def job(logger):
            ExtractorService(logger).extract_all_id()
            messagebox.showinfo("完成", "已完成：全部提取id")
        run_in_thread(job)

    def action_build_mod():
        current_cfg = load_config()

        submodule_name = simpledialog.askstring(
            "SubModule名称",
            "请输入SubModule名称：",
            initialvalue=current_cfg["submodule_name_default"],
            parent=root
        )
        if submodule_name is None:
            return

        submodule_id = simpledialog.askstring(
            "SubModule ID",
            "请输入SubModule ID：",
            initialvalue=current_cfg["submodule_id_default"],
            parent=root
        )
        if submodule_id is None:
            return

        def job(logger):
            ModBuilderService(logger).build_mod(submodule_name=submodule_name, submodule_id=submodule_id)
            messagebox.showinfo("完成", "已完成：整理成翻译MOD\n回写XML会自动生成到 5.待回写文件")
        run_in_thread(job)

    def action_transfer():
        dialog = tk.Toplevel(root)
        dialog.title("翻译转移")
        dialog.geometry("470x270")
        dialog.resizable(False, False)
        dialog.transient(root)
        dialog.grab_set()

        label = tk.Label(dialog, text="请选择翻译转移规则：", font=("微软雅黑", 11))
        label.pack(pady=(20, 10))

        def do_transfer_id_text():
            ok = messagebox.askyesno(
                "确认",
                "按“ID + MOD原文严格对齐（推荐）”执行翻译转移吗？\n会使用“额外模块：翻译转移/1.旧翻译前文件”和“2.旧翻译后文件”进行匹配。",
                parent=dialog
            )
            if not ok:
                return

            dialog.destroy()

            def job(logger):
                TransferService(logger).transfer(mode="id_text_strict")
                messagebox.showinfo("完成", "已完成：翻译转移（ID + MOD原文严格对齐）")
            run_in_thread(job)

        def do_transfer_mod_text():
            ok = messagebox.askyesno(
                "确认",
                "按“MOD原文对齐”执行翻译转移吗？\n将忽略 ID，只按去掉 {=xxxx} 前缀后的旧 MOD 原文匹配。\n若同一原文存在多个不同旧翻译，程序会自动跳过歧义项。",
                parent=dialog
            )
            if not ok:
                return

            dialog.destroy()

            def job(logger):
                TransferService(logger).transfer(mode="mod_text")
                messagebox.showinfo("完成", "已完成：翻译转移（MOD原文对齐）")
            run_in_thread(job)

        def do_transfer_mod_and_base_text():
            ok = messagebox.askyesno(
                "确认",
                "按“MOD原文和本体原文对齐”执行翻译转移吗？\n将忽略 ID，只按去掉 {=xxxx} 前缀后的旧 MOD 原文或本体原文匹配。\n本体原文匹配时，会优先使用 0.霸主本体汉化XML 里的对应汉化。\n若同一原文存在多个不同旧翻译，程序会自动跳过歧义项。",
                parent=dialog
            )
            if not ok:
                return

            dialog.destroy()

            def job(logger):
                TransferService(logger).transfer(mode="mod_and_base_text")
                messagebox.showinfo("完成", "已完成：翻译转移（MOD原文和本体原文对齐）")
            run_in_thread(job)

        btn1 = tk.Button(dialog, text="1. ID + MOD原文严格对齐（推荐）", width=40, height=2, command=do_transfer_id_text)
        btn1.pack(pady=6)

        btn2 = tk.Button(dialog, text="2. MOD原文对齐", width=40, height=2, command=do_transfer_mod_text)
        btn2.pack(pady=6)

        btn3 = tk.Button(dialog, text="3. MOD原文和本体原文对齐", width=40, height=2, command=do_transfer_mod_and_base_text)
        btn3.pack(pady=6)

        btn4 = tk.Button(dialog, text="取消", width=40, height=1, command=dialog.destroy)
        btn4.pack(pady=(8, 0))

    def action_temp_extract():
        ok = messagebox.askyesno(
            "确认",
            "执行“额外模块：临时文本提取”吗？\n会扫描“额外模块：临时文本提取/1.原文件”，并输出到“2.提取结果”。"
        )
        if not ok:
            return

        def job(logger):
            TempTextExtractorService(logger).extract()
            messagebox.showinfo("完成", "已完成：额外模块-临时文本提取")
        run_in_thread(job)

    def action_clear_logs():
        log_box.delete("1.0", tk.END)
        LOG_FILE.write_text("", encoding="utf-8")
        if current_logger["obj"] is not None:
            current_logger["obj"].clear()
        messagebox.showinfo("完成", "已清空日志窗口和日志txt")

    def action_clear_files():
        dialog = tk.Toplevel(root)
        dialog.title("清空文件")
        dialog.geometry("420x190")
        dialog.resizable(False, False)
        dialog.transient(root)
        dialog.grab_set()

        label = tk.Label(dialog, text="请选择要执行的操作：", font=("微软雅黑", 11))
        label.pack(pady=(20, 10))

        def do_clear_source():
            ok = messagebox.askyesno("确认", "确定要删除所有 1.原文件 吗？", parent=dialog)
            if not ok:
                return

            dialog.destroy()

            def job(logger):
                CleanerService(logger).clear_source_files()
                messagebox.showinfo("完成", "已完成：删除原文件")
            run_in_thread(job)

        def do_clear_generated():
            ok = messagebox.askyesno(
                "确认",
                "确定要删除其余生成文件吗？\n将清空 2.翻译前文件、3.翻译后文件、4.最终翻译文件、5.待回写文件、9.翻译MOD、额外模块：翻译转移、额外模块：临时文本提取。",
                parent=dialog
            )
            if not ok:
                return

            dialog.destroy()

            def job(logger):
                CleanerService(logger).clear_generated_files()
                messagebox.showinfo("完成", "已完成：删除其余生成文件")
            run_in_thread(job)

        btn1 = tk.Button(dialog, text="1. 删除原文件", width=34, height=2, command=do_clear_source)
        btn1.pack(pady=8)

        btn2 = tk.Button(dialog, text="2. 删除其余生成文件", width=34, height=2, command=do_clear_generated)
        btn2.pack(pady=8)

        btn3 = tk.Button(dialog, text="取消", width=34, height=1, command=dialog.destroy)
        btn3.pack(pady=(6, 0))

    buttons = [
        ("使用教程", action_open_tutorial),
        ("1. 全部重置成初始状态", action_reset_all),
        ("2. 补全json文件的新规则", action_patch_json),
        ("3. 提取key和id（智能排除冲突key）", action_extract_smart),
        ("4. 全部提取id", action_extract_all_id),
        ("5. 整理成翻译MOD", action_build_mod),
        ("6. 翻译转移", action_transfer),
        ("7. 临时文本提取", action_temp_extract),
        ("8. 清空日志窗口和日志txt", action_clear_logs),
        ("9. 清空文件", action_clear_files),
    ]

    for i, (text, cmd) in enumerate(buttons):
        btn = tk.Button(btn_frame, text=text, width=30, height=2, command=cmd)
        btn.grid(row=i // 3, column=i % 3, padx=8, pady=8, sticky="ew")

    for c in range(3):
        btn_frame.grid_columnconfigure(c, weight=1)

    foot = tk.Label(
        root,
        text="日志会同步输出到根目录：霸主翻译助手_日志.txt",
        font=("微软雅黑", 9),
        fg="gray"
    )
    foot.pack(side="bottom", pady=6)

    root.mainloop()