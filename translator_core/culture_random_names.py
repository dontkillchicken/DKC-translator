from .xml_util import (
    parse_attr_value,
    write_translation_xml,
    save_id_metadata,
    find_object_id_with_attr,
    parse_xml,
    strip_ns,
)


LIST_TAGS = ["male_names", "female_names", "clan_names"]


class CultureRandomNamesService:
    def __init__(self, logger, whitelist, id_attribute_candidates):
        self.logger = logger
        self.whitelist = whitelist
        self.id_attribute_candidates = id_attribute_candidates

    def process_smart(self, work_root, pre_dir, post_dir, meta_dir, file_entries):
        self.logger.log("【文化随机名】开始特殊提取。")

        for xml_path, info in file_entries.items():
            output_stem = info["output_stem"]
            root_tag, culture_data = self._parse_culture_file(xml_path)

            culture_key_items = []
            culture_id_items = []
            culture_id_metas = []

            random_key_items = []
            random_id_items = []
            random_id_metas = []

            for culture_id, culture_info in culture_data.items():
                for e in culture_info["attrs"]:
                    if e["key"]:
                        culture_key_items.append((e["key"], e["text"]))
                    else:
                        culture_id_items.append((e["string_id"], e["text"]))
                        culture_id_metas.append({
                            "record_type": "attr",
                            "root_tag": root_tag,
                            "element_tag": "Culture",
                            "owner_element_tag": "Culture",
                            "obj_id": culture_id,
                            "obj_id_attr_name": culture_info["obj_id_attr_name"],
                            "attr_name": e["attr_name"],
                            "string_id": e["string_id"],
                        })

                for list_tag in LIST_TAGS:
                    entries = culture_info[list_tag]
                    if not entries:
                        continue

                    all_have_key = all(e["key"] for e in entries)

                    if all_have_key:
                        for e in entries:
                            random_key_items.append((e["key"], e["text"]))
                        self.logger.log(
                            f"【文化随机名】{xml_path.name} / {culture_id}/{list_tag} 全都有key，合并进 {output_stem}_random_names_key.xml"
                        )
                    else:
                        for e in entries:
                            random_id_items.append((e["string_id"], e["text"]))
                            random_id_metas.append({
                                "record_type": "name_list",
                                "root_tag": root_tag,
                                "culture_id": culture_id,
                                "obj_id_attr_name": culture_info["obj_id_attr_name"],
                                "list_tag": list_tag,
                                "string_id": e["string_id"],
                                "order": e["order"],
                            })
                        self.logger.log(
                            f"【文化随机名】{xml_path.name} / {culture_id}/{list_tag} 存在缺key条目，合并进 {output_stem}_random_names_id.xml"
                        )

            if culture_key_items:
                out_name = f"{output_stem}_culture_key.xml"
                write_translation_xml(pre_dir / out_name, culture_key_items)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(culture_key_items)} 条")

            if culture_id_items:
                out_name = f"{output_stem}_culture_id.xml"
                meta_name = f"{output_stem}_culture_id.json"
                write_translation_xml(pre_dir / out_name, culture_id_items)
                save_id_metadata(meta_dir / meta_name, culture_id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(culture_id_items)} 条")

            if random_key_items:
                out_name = f"{output_stem}_random_names_key.xml"
                write_translation_xml(pre_dir / out_name, random_key_items)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(random_key_items)} 条")

            if random_id_items:
                out_name = f"{output_stem}_random_names_id.xml"
                meta_name = f"{output_stem}_random_names_id.json"
                write_translation_xml(pre_dir / out_name, random_id_items)
                save_id_metadata(meta_dir / meta_name, random_id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(random_id_items)} 条")

        self.logger.log("【文化随机名】特殊提取完成。")

    def process_all_id(self, work_root, pre_dir, meta_dir, file_entries):
        self.logger.log("【文化随机名】开始执行：全部提取id")

        for xml_path, info in file_entries.items():
            output_stem = info["output_stem"]
            root_tag, culture_data = self._parse_culture_file(xml_path)

            culture_id_items = []
            culture_id_metas = []

            random_id_items = []
            random_id_metas = []

            for culture_id, culture_info in culture_data.items():
                for e in culture_info["attrs"]:
                    culture_id_items.append((e["string_id"], e["text"]))
                    culture_id_metas.append({
                        "record_type": "attr",
                        "root_tag": root_tag,
                        "element_tag": "Culture",
                        "owner_element_tag": "Culture",
                        "obj_id": culture_id,
                        "obj_id_attr_name": culture_info["obj_id_attr_name"],
                        "attr_name": e["attr_name"],
                        "string_id": e["string_id"],
                    })

                for list_tag in LIST_TAGS:
                    entries = culture_info[list_tag]
                    for e in entries:
                        random_id_items.append((e["string_id"], e["text"]))
                        random_id_metas.append({
                            "record_type": "name_list",
                            "root_tag": root_tag,
                            "culture_id": culture_id,
                            "obj_id_attr_name": culture_info["obj_id_attr_name"],
                            "list_tag": list_tag,
                            "string_id": e["string_id"],
                            "order": e["order"],
                        })

            if culture_id_items:
                out_name = f"{output_stem}_culture_id.xml"
                meta_name = f"{output_stem}_culture_id.json"
                write_translation_xml(pre_dir / out_name, culture_id_items)
                save_id_metadata(meta_dir / meta_name, culture_id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(culture_id_items)} 条")

            if random_id_items:
                out_name = f"{output_stem}_random_names_id.xml"
                meta_name = f"{output_stem}_random_names_id.json"
                write_translation_xml(pre_dir / out_name, random_id_items)
                save_id_metadata(meta_dir / meta_name, random_id_metas)
                self.logger.log(f"生成：{work_root.name}/2.翻译前文件/{out_name} 共 {len(random_id_items)} 条")

        self.logger.log("【文化随机名】全部提取id完成。")

    def _parse_culture_file(self, xml_path):
        tree = parse_xml(xml_path)
        root = tree.getroot()
        root_tag = strip_ns(root.tag)

        culture_data = {}

        for culture in root.findall(".//Culture"):
            obj_id_attr_name, culture_id = find_object_id_with_attr(culture, self.id_attribute_candidates)
            if not culture_id:
                continue

            data = {
                "obj_id_attr_name": obj_id_attr_name or "id",
                "attrs": [],
                "male_names": [],
                "female_names": [],
                "clan_names": [],
            }

            for attr_name in self.whitelist:
                if attr_name in culture.attrib:
                    raw_val = str(culture.attrib.get(attr_name, "")).strip()
                    if raw_val:
                        key, text = parse_attr_value(raw_val)
                        text = text.strip()
                        if not text:
                            continue

                        string_id = culture_id if attr_name == "name" else f"{culture_id}_{attr_name}"
                        data["attrs"].append({
                            "attr_name": attr_name,
                            "string_id": string_id,
                            "key": key,
                            "text": text,
                        })

            for list_tag in LIST_TAGS:
                parent = culture.find(list_tag)
                if parent is None:
                    continue

                order = 0
                for node in parent.findall("name"):
                    raw_val = str(node.attrib.get("name", "")).strip()
                    if not raw_val:
                        continue

                    key, text = parse_attr_value(raw_val)
                    text = text.strip()
                    if not text:
                        continue

                    string_id = f"{culture_id}_{list_tag}_{order}"

                    data[list_tag].append({
                        "string_id": string_id,
                        "key": key,
                        "text": text,
                        "order": order,
                    })
                    order += 1

            culture_data[culture_id] = data

        return root_tag, culture_data

    def _strip_ns(self, tag):
        if "}" in tag:
            return tag.split("}", 1)[1]
        return tag