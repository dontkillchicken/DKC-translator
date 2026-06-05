from collections import defaultdict
import xml.etree.ElementTree as ET

from .config import (
    MOD_OUTPUT_DIR,
    DEPEND_MODULES,
    load_config,
    get_preset_whitelist,
    get_preset_id_attribute_candidates,
)
from .xml_util import (
    discover_work_roots,
    get_source_dir,
    get_pre_dir,
    get_post_dir,
    get_final_dir,
    get_rewrite_dir,
    get_meta_dir,
    clear_dir,
    ensure_dir,
    iter_xml_files,
    load_id_metadata,
    parse_translation_result_xml,
    copy_file,
    safe_output_stem,
    build_string_id,
    parse_attr_value,
    build_parent_map,
    find_nearest_object_owner,
    strip_ns,
)
from .logger_util import AppLogger


class ModBuilderService:
    def __init__(self, logger: AppLogger):
        self.logger = logger
        self.cfg = load_config()
        self.language_name = self.cfg["language_name"]
        self.subtitle_extension = self.cfg["language_subtitle_extension"]
        self.supported_iso = self.cfg["language_supported_iso"]
        self.submodule_version = self.cfg["submodule_version"]
        self.max_templates = self.cfg["xslt_max_templates_per_file"]

    def build_mod(self, submodule_name: str = "", submodule_id: str = ""):
        if not submodule_name.strip():
            submodule_name = self.cfg["submodule_name_default"]
        if not submodule_id.strip():
            submodule_id = self.cfg["submodule_id_default"]

        self.logger.log(f"开始执行：整理成翻译MOD，SubModule={submodule_name}/{submodule_id}")
        roots = discover_work_roots()
        if not roots:
            self.logger.log("未发现 1. 到 8. 开头的工作目录。")
            return

        clear_dir(MOD_OUTPUT_DIR)

        mod_root_dir = MOD_OUTPUT_DIR / submodule_name
        module_data_dir = mod_root_dir / "ModuleData"
        languages_dir = module_data_dir / "Languages"
        languages_cns_dir = languages_dir / "CNs"
        mod_rewrite_root_dir = MOD_OUTPUT_DIR / "待处理回写文件"

        ensure_dir(mod_root_dir)
        ensure_dir(module_data_dir)
        ensure_dir(languages_dir)
        ensure_dir(languages_cns_dir)
        ensure_dir(mod_rewrite_root_dir)

        all_key_files = []
        key_file_seen = set()
        copied_key_files = set()
        xml_nodes = []

        for work_root in roots:
            source_dir = get_source_dir(work_root)
            pre_dir = get_pre_dir(work_root)
            post_dir = get_post_dir(work_root)
            rewrite_dir = get_rewrite_dir(work_root)
            meta_dir = get_meta_dir(work_root)
            final_dir = get_final_dir(work_root)

            ensure_dir(final_dir)
            clear_dir(final_dir)

            ensure_dir(rewrite_dir)
            clear_dir(rewrite_dir)

            source_stem_map = self._build_source_stem_map(source_dir)

            if post_dir.exists():
                for xml_path in iter_xml_files(post_dir):
                    self._handle_mod_input_xml(
                        xml_path=xml_path,
                        source_stem_map=source_stem_map,
                        meta_dir=meta_dir,
                        final_dir=final_dir,
                        languages_cns_dir=languages_cns_dir,
                        all_key_files=all_key_files,
                        key_file_seen=key_file_seen,
                        copied_key_files=copied_key_files,
                        xml_nodes=xml_nodes,
                        from_label="3.翻译后文件"
                    )

            if pre_dir.exists():
                for xml_path in iter_xml_files(pre_dir):
                    if self._is_corresponding_source_missing(xml_path, source_stem_map):
                        self._copy_as_key_file(
                            src_xml=xml_path,
                            final_dir=final_dir,
                            languages_cns_dir=languages_cns_dir,
                            all_key_files=all_key_files,
                            key_file_seen=key_file_seen,
                            copied_key_files=copied_key_files
                        )
                        self.logger.log(f"在 2.翻译前文件 找不到对应原文件，按key处理：{xml_path.name}")

            self._build_rewrite_files_for_work_root(
                work_root=work_root,
                source_stem_map=source_stem_map,
                rewrite_dir=rewrite_dir,
                post_dir=post_dir,
                mod_rewrite_root_dir=mod_rewrite_root_dir
            )

        if all_key_files:
            language_data_text = self._build_language_data(all_key_files)
            (languages_cns_dir / "language_data.xml").write_text(language_data_text, encoding="utf-8")
            self.logger.log("已生成 Languages/CNs/language_data.xml")

        submodule_text = self._build_submodule(xml_nodes, submodule_name, submodule_id)
        (mod_root_dir / "SubModule.xml").write_text(submodule_text, encoding="utf-8")
        self.logger.log("已生成 SubModule.xml")
        self.logger.log(f"整理成翻译MOD完成：{mod_root_dir}")

    def _handle_mod_input_xml(
        self,
        xml_path,
        source_stem_map,
        meta_dir,
        final_dir,
        languages_cns_dir,
        all_key_files,
        key_file_seen,
        copied_key_files,
        xml_nodes,
        from_label=""
    ):
        name = xml_path.name

        if "自动参考" in name:
            self.logger.log(f"跳过自动参考文件：{name}")
            return

        if self._is_corresponding_source_missing(xml_path, source_stem_map):
            self._copy_as_key_file(
                src_xml=xml_path,
                final_dir=final_dir,
                languages_cns_dir=languages_cns_dir,
                all_key_files=all_key_files,
                key_file_seen=key_file_seen,
                copied_key_files=copied_key_files
            )
            self.logger.log(f"在 {from_label} 找不到对应原文件，按key处理：{name}")
            return

        if name.endswith("_key.xml"):
            self._copy_as_key_file(
                src_xml=xml_path,
                final_dir=final_dir,
                languages_cns_dir=languages_cns_dir,
                all_key_files=all_key_files,
                key_file_seen=key_file_seen,
                copied_key_files=copied_key_files
            )
            self.logger.log(f"已加入key语言文件：{name}")
            return

        translated_map = parse_translation_result_xml(xml_path)
        if not translated_map:
            self.logger.log(f"未识别到可用字符串，跳过：{name}")
            return

        meta_path = meta_dir / f"{xml_path.stem}.json"
        metas = load_id_metadata(meta_path)

        if not metas:
            self._copy_as_key_file(
                src_xml=xml_path,
                final_dir=final_dir,
                languages_cns_dir=languages_cns_dir,
                all_key_files=all_key_files,
                key_file_seen=key_file_seen,
                copied_key_files=copied_key_files
            )
            self.logger.log(f"找不到metadata，按key处理：{name}")
            return

        root_tag = self._normalize_xml_root_tag(metas)

        rows = []
        name_list_group = defaultdict(list)

        for m in metas:
            sid = m["string_id"]
            if sid not in translated_map:
                continue

            if m.get("record_type") == "name_list":
                name_list_group[(m["culture_id"], m["list_tag"], m.get("obj_id_attr_name", "id"))].append({
                    "order": m["order"],
                    "text": translated_map[sid]
                })
            elif m.get("record_type") == "text_node":
                rows.append({
                    "kind": "text_node",
                    "owner_element_tag": m["owner_element_tag"],
                    "element_tag": m["element_tag"],
                    "obj_id": m["obj_id"],
                    "obj_id_attr_name": m.get("obj_id_attr_name", "id"),
                    "text": translated_map[sid]
                })
            else:
                rows.append({
                    "kind": "attr",
                    "element_tag": m["element_tag"],
                    "obj_id": m["obj_id"],
                    "obj_id_attr_name": m.get("obj_id_attr_name", "id"),
                    "attr_name": m["attr_name"],
                    "text": translated_map[sid]
                })

        for (culture_id, list_tag, obj_id_attr_name), names in name_list_group.items():
            names = sorted(names, key=lambda x: x["order"])
            rows.append({
                "kind": "name_list",
                "culture_id": culture_id,
                "obj_id_attr_name": obj_id_attr_name,
                "list_tag": list_tag,
                "names": [n["text"] for n in names]
            })

        if not rows:
            self.logger.log(f"翻译文件没有有效条目，跳过：{xml_path.name}")
            return

        chunks = self._split_chunks(rows, self.max_templates)
        for idx, chunk in enumerate(chunks, start=1):
            if idx == 1:
                xslt_name = f"{xml_path.stem}.xslt"
                node_path = xml_path.stem
            else:
                xslt_name = f"{xml_path.stem}_{idx}.xslt"
                node_path = f"{xml_path.stem}_{idx}"

            xslt_text = self._build_compact_xslt(chunk)

            module_data_xslt_path = languages_cns_dir.parent.parent / xslt_name
            module_data_xslt_path.write_text(xslt_text, encoding="utf-8")
            copy_file(module_data_xslt_path, final_dir / xslt_name)

            xml_nodes.append((root_tag, node_path))
            self.logger.log(f"已生成XSLT：{xslt_name}，模板数：{len(chunk)}")

        copy_file(xml_path, final_dir / xml_path.name)

    def _stem_without_suffix(self, stem: str) -> str:
        suffixes = [
            "_random_names_key",
            "_random_names_id",
            "_culture_key",
            "_culture_id",
            "_key",
            "_id",
        ]
        for suffix in suffixes:
            if stem.endswith(suffix):
                return stem[:-len(suffix)]
        return stem

    def _build_source_stem_map(self, source_dir):
        result = {}
        if not source_dir.exists():
            return result

        used_names = set()
        for xml_path in iter_xml_files(source_dir):
            output_stem = safe_output_stem(xml_path, used_names)
            result[output_stem] = xml_path
        return result

    def _is_corresponding_source_missing(self, xml_path, source_stem_map):
        output_stem = self._stem_without_suffix(xml_path.stem)
        return output_stem not in source_stem_map

    def _copy_as_key_file(
        self,
        src_xml,
        final_dir,
        languages_cns_dir,
        all_key_files,
        key_file_seen,
        copied_key_files
    ):
        name = src_xml.name

        if name not in copied_key_files:
            copy_file(src_xml, final_dir / name)
            copy_file(src_xml, languages_cns_dir / name)
            copied_key_files.add(name)

        if name not in key_file_seen:
            all_key_files.append(name)
            key_file_seen.add(name)

    def _build_rewrite_files_for_work_root(self, work_root, source_stem_map, rewrite_dir, post_dir, mod_rewrite_root_dir):
        source_dir = get_source_dir(work_root)
        whitelist = get_preset_whitelist(work_root.name)
        id_candidates = get_preset_id_attribute_candidates(work_root.name)

        if not source_dir.exists():
            return

        ensure_dir(rewrite_dir)
        out_root = mod_rewrite_root_dir / work_root.name
        ensure_dir(out_root)

        rewritten_count = 0

        for output_stem, source_xml_path in source_stem_map.items():
            post_key_path = post_dir / f"{output_stem}_key.xml"
            post_id_path = post_dir / f"{output_stem}_id.xml"

            key_map = parse_translation_result_xml(post_key_path) if post_key_path.exists() else {}
            id_map = parse_translation_result_xml(post_id_path) if post_id_path.exists() else {}

            if not key_map and not id_map:
                continue

            try:
                rewritten_tree = self._rewrite_source_xml(source_xml_path, whitelist, id_candidates, key_map, id_map)
                if not rewritten_tree:
                    continue

                rel_path = source_xml_path.relative_to(source_dir)

                work_output_path = rewrite_dir / rel_path
                mod_output_path = out_root / rel_path

                ensure_dir(work_output_path.parent)
                ensure_dir(mod_output_path.parent)

                rewritten_tree.write(work_output_path, encoding="utf-8", xml_declaration=True)
                rewritten_tree.write(mod_output_path, encoding="utf-8", xml_declaration=True)

                rewritten_count += 1
                self.logger.log(f"已自动生成回写XML：{work_root.name}/5.待回写文件/{rel_path}")
            except Exception as e:
                self.logger.log(f"回写失败：{work_root.name}/{source_xml_path.name} / {e}")

        if rewritten_count:
            self.logger.log(f"{work_root.name} 回写文件生成完成，共 {rewritten_count} 个")

    def _rewrite_source_xml(self, source_xml_path, whitelist, id_candidates, key_map, id_map):
        tree = ET.parse(source_xml_path)
        root = tree.getroot()
        parent_map = build_parent_map(root)
        changed = False
        whitelist_set = {str(x).strip() for x in whitelist if str(x).strip()}

        for elem in root.iter():
            if not isinstance(elem.tag, str):
                continue

            owner_elem, obj_id_attr_name, obj_id = find_nearest_object_owner(elem, parent_map, id_candidates)
            if not obj_id:
                continue

            element_tag = strip_ns(elem.tag)

            for attr_name in whitelist:
                if attr_name not in elem.attrib:
                    continue

                raw_val = elem.attrib.get(attr_name, "").strip()
                if not raw_val:
                    continue

                key, _text = parse_attr_value(raw_val)
                translated = None

                if key and key in key_map:
                    translated = key_map[key]
                else:
                    string_id = build_string_id(obj_id, attr_name)
                    if string_id in id_map:
                        translated = id_map[string_id]

                if translated is None:
                    continue

                if key:
                    elem.set(attr_name, f"{{={key}}}{translated}")
                else:
                    elem.set(attr_name, translated)

                changed = True

            raw_text = (elem.text or "").strip()
            if raw_text:
                key, _text = parse_attr_value(raw_text)
                translated = None

                if key and key in key_map:
                    translated = key_map[key]
                else:
                    if key or element_tag in whitelist_set:
                        string_id = build_string_id(obj_id, element_tag)
                        if string_id in id_map:
                            translated = id_map[string_id]

                if translated is not None:
                    if key:
                        elem.text = f"{{={key}}}{translated}"
                    else:
                        elem.text = translated
                    changed = True

        if not changed:
            return None

        return tree

    def _normalize_xml_root_tag(self, metas):
        if not metas:
            return ""

        root_tag = metas[0].get("root_tag", "")

        if root_tag == "strings":
            return "GameText"

        for m in metas:
            if m.get("element_tag") == "string":
                return "GameText"

        return root_tag

    def _split_chunks(self, data, chunk_size):
        return [data[i:i + chunk_size] for i in range(0, len(data), chunk_size)]

    def _esc(self, s: str) -> str:
        return "" if s is None else str(s).replace('"', '&quot;')

    def _build_compact_xslt(self, rows):
        lines = [
            '<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">',
            '<xsl:output omit-xml-declaration="yes"/>',
            '<xsl:template match="@*|node()"><xsl:copy><xsl:apply-templates select="@*|node()"/></xsl:copy></xsl:template>',
        ]

        for row in rows:
            if row["kind"] == "attr":
                element_tag = self._esc(row["element_tag"])
                obj_id = self._esc(row["obj_id"])
                obj_id_attr_name = self._esc(row.get("obj_id_attr_name", "id"))
                attr_name = self._esc(row["attr_name"])
                text = self._esc(row["text"])

                lines.append(
                    f'<xsl:template match="{element_tag}[@{obj_id_attr_name}=\'{obj_id}\']/@{attr_name}"><xsl:attribute name="{attr_name}">{text}</xsl:attribute></xsl:template>'
                )

            elif row["kind"] == "text_node":
                owner_element_tag = self._esc(row["owner_element_tag"])
                element_tag = self._esc(row["element_tag"])
                obj_id = self._esc(row["obj_id"])
                obj_id_attr_name = self._esc(row.get("obj_id_attr_name", "id"))
                text = self._esc(row["text"])

                if owner_element_tag == element_tag:
                    match_expr = f"{element_tag}[@{obj_id_attr_name}='{obj_id}']/text()"
                else:
                    match_expr = f"{owner_element_tag}[@{obj_id_attr_name}='{obj_id}']/{element_tag}/text()"

                lines.append(
                    f'<xsl:template match="{match_expr}"><xsl:value-of select="\'{text}\'"/></xsl:template>'
                )

            elif row["kind"] == "name_list":
                culture_id = self._esc(row["culture_id"])
                obj_id_attr_name = self._esc(row.get("obj_id_attr_name", "id"))
                list_tag = self._esc(row["list_tag"])
                inner = "".join([f'<name name="{self._esc(name_text)}" />' for name_text in row["names"]])
                lines.append(
                    f'<xsl:template match="Culture[@{obj_id_attr_name}=\'{culture_id}\']/{list_tag}"><{list_tag}>{inner}</{list_tag}></xsl:template>'
                )

        lines.append('</xsl:stylesheet>')
        return "\n".join(lines)

    def _build_language_data(self, file_names):
        lines = [
            '<?xml version="1.0" encoding="utf-8"?>',
            f'<LanguageData id="{self.language_name}">'
        ]
        for name in sorted(file_names):
            lines.append(f'  <LanguageFile xml_path="CNs/{name}" />')
        lines.append('</LanguageData>')
        return "\n".join(lines)

    def _build_submodule(self, xml_nodes, submodule_name, submodule_id):
        lines = [
            '<?xml version="1.0" encoding="utf-8"?>',
            '<Module>',
            f'    <Name value="{submodule_name}"/>',
            f'    <Id value="{submodule_id}"/>',
            f'    <Version value="{self.submodule_version}"/>',
            '    <DependedModules>',
        ]
        for dep in DEPEND_MODULES:
            lines.append(f'        <DependedModule Id="{dep}" />')
        lines.extend([
            '    </DependedModules>',
            '    <Xmls>',
        ])

        for root_tag, node_path in xml_nodes:
            lines.extend([
                '        <XmlNode>',
                f'            <XmlName id="{root_tag}" path="{node_path}"/>',
                '        </XmlNode>'
            ])

        lines.extend([
            '    </Xmls>',
            '</Module>'
        ])
        return "\n".join(lines)