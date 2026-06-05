from dataclasses import dataclass
from pathlib import Path
from typing import Optional

@dataclass
class XmlEntry:
    source_folder: str
    source_file: Path
    output_stem: str
    root_tag: str
    element_tag: str
    obj_id: str
    attr_name: str
    string_id: str
    key: Optional[str]
    text: str
    raw_attr_value: str

@dataclass
class IdMeta:
    root_tag: str
    element_tag: str
    obj_id: str
    attr_name: str
    string_id: str
    source_xml_name: str