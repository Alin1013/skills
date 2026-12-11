#!/usr/bin/env python3
"""把可变层级的测试点主题树写成右向逻辑图，并回读校验。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import BadZipFile, ZipFile


Node = tuple[str, tuple["Node", ...]]
LOGIC_RIGHT = "org.xmind.ui.logic.right"


def read_node(data: object, location: str = "根主题") -> Node:
    """校验指定路径的 JSON 节点，并返回可精确比对的主题树。"""
    if not isinstance(data, dict):
        raise ValueError(f"{location} 必须是对象")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title.splitlines()) != 1:
        raise ValueError(f"{location} 的 title 必须是非空单行文本")
    children = data.get("children", [])
    if not isinstance(children, list):
        raise ValueError(f"{location} 的 children 必须是数组")
    title = title.strip()
    nodes = tuple(
        read_node(child, f"{location}/{title}[{index}]")
        for index, child in enumerate(children, start=1)
    )
    if len({child_title for child_title, _ in nodes}) != len(nodes):
        raise ValueError(f"{location} 有重复的子主题标题")
    return title, nodes


def archive_node(topic: object) -> Node:
    """读取归档中一个主题的标题和附属节点，保留原始顺序。"""
    if not isinstance(topic, dict) or not isinstance(topic.get("title"), str):
        raise ValueError("content.json 存在缺少标题的主题")
    children = topic.get("children", {})
    if not isinstance(children, dict) or not isinstance(children.get("attached", []), list):
        raise ValueError("content.json 的附属主题结构不正确")
    return topic["title"], tuple(archive_node(child) for child in children.get("attached", []))


def count_leaves(node: Node) -> int:
    """按叶子统计测试点，使同一模块内的短路径和长路径均能计数。"""
    children = node[1]
    return sum(count_leaves(child) for child in children) if children else 1


def verify(path: Path, expected: Node, *, require_logic_right: bool = False) -> dict[str, int]:
    """核对归档与预期主题树完全一致，并返回实际模块和测试点数量。"""
    with ZipFile(path) as archive:
        damaged_member = archive.testzip()
        if damaged_member:
            raise ValueError(f"归档成员校验失败：{damaged_member}")
        if "content.json" not in archive.namelist():
            raise ValueError("归档缺少现代 XMind 使用的 content.json")
        sheets = json.loads(archive.read("content.json"))
    if not isinstance(sheets, list) or len(sheets) != 1 or not isinstance(sheets[0], dict):
        raise ValueError("导图需要恰好一个工作表")
    root = sheets[0].get("rootTopic")
    actual = archive_node(root)
    if actual != expected:
        raise ValueError("导图有主题丢失、增加、改名或顺序变动，请检查导出结果")
    if require_logic_right and root.get("structureClass") != LOGIC_RIGHT:
        raise ValueError("导图需要使用右向逻辑图")
    # 一级测试点可以与模块分支并列。全部是测试点时，根主题就是唯一的模块。
    grouped_modules = sum(bool(children) for _, children in actual[1])
    return {
        "modules": grouped_modules or 1,
        "test_points": count_leaves(actual),
    }


def generate(path: Path, tree: Node) -> dict[str, int]:
    """用 xmindpy 生成并验证归档，通过后写入一个新的输出文件。"""
    from xmindpy import Workbook

    def build_topic(node: Node) -> dict[str, object]:
        """递归序列化附属主题，保留中文标题、分支顺序和原有深度。"""
        title, children = node
        topic: dict[str, object] = {"title": title}
        if children:
            topic["children"] = {"attached": [build_topic(child) for child in children]}
        return topic

    root = build_topic(tree)
    root["structureClass"] = LOGIC_RIGHT
    # 内嵌画布和主题属性让独立归档也带有样例的根主题与分支配色。
    theme = {
        "map": {
            "svg:fill": "#ffffff",
            "multi-line-colors": "#F9423A #F6A04D #F3D321 #00BC7B #486AFF #4D49BE",
        },
        "centralTopic": {
            "svg:fill": "#000229",
            "fo:color": "#ffffff",
            "shape-class": "org.xmind.topicShape.roundedRect",
        },
    }
    styled_theme = {part: {"id": str(uuid4()), "properties": properties} for part, properties in theme.items()}
    workbook = Workbook.from_content([{"title": tree[0], "rootTopic": root, "theme": styled_theme}])
    with TemporaryDirectory(prefix=".xmind-", dir=path.parent) as scratch:
        draft = Path(scratch) / "map.xmind"
        workbook.save(str(draft))
        result = verify(draft, tree, require_logic_right=True)
        # 在同一文件系统发布已校验的完整归档，且保留目标位置已有的文件。
        os.link(draft, path)
    return result


def main() -> int:
    """读取主题树并执行生成或校验，以 JSON 输出实际模块和测试点数。"""
    parser = argparse.ArgumentParser(description="生成或回读校验测试点 XMind")
    parser.add_argument("command", choices=("generate", "verify"))
    parser.add_argument("outline", type=Path, help="UTF-8 主题树 JSON")
    parser.add_argument("xmind", type=Path, help="待生成或验证的 .xmind 文件")
    parser.add_argument("--require-logic-right", action="store_true", help="同时核对右向逻辑图布局")
    args = parser.parse_args()
    if args.xmind.suffix.lower() != ".xmind":
        parser.error("XMind 文件的扩展名必须是 .xmind")

    try:
        tree = read_node(json.loads(args.outline.read_text(encoding="utf-8")))
        if not tree[1]:
            raise ValueError("根主题至少需要一个子主题")
        if args.command == "generate":
            result = generate(args.xmind, tree)
        else:
            result = verify(args.xmind, tree, require_logic_right=args.require_logic_right)
    except ImportError as error:
        print(f"无法加载 xmindpy，请使用导出文档里的隔离运行方式：{error}", file=sys.stderr)
        return 1
    except (BadZipFile, OSError, ValueError) as error:
        print(f"XMind 处理失败：{error}", file=sys.stderr)
        return 1

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
