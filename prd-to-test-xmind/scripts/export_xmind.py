#!/usr/bin/env python3
"""把四层测试点主题树写成现代 XMind，并校验导出后的主题和统计。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile


Node = tuple[str, tuple["Node", ...]]


def read_node(data: object, location: str = "根主题", depth: int = 0) -> Node:
    """校验指定路径的 JSON 节点，并返回可精确比对的主题树。"""
    if not isinstance(data, dict):
        raise ValueError(f"{location} 必须是对象")
    title = data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title.splitlines()) != 1:
        raise ValueError(f"{location} 的 title 必须是非空单行文本")
    title = title.strip()
    children = data.get("children", [])
    if not isinstance(children, list):
        raise ValueError(f"{location} 的 children 必须是数组")
    # 只有第四层是测试点，固定深度让回读统计无需猜测节点含义。
    if depth == 3:
        if children:
            raise ValueError(f"{location} 的测试点必须是叶子节点")
        return title, ()
    if not children:
        raise ValueError(f"{location} 缺少下一级主题")
    nodes = tuple(
        read_node(child, f"{location}/{title}[{index}]", depth + 1)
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


def verify(path: Path, expected: Node) -> dict[str, int]:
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
    actual = archive_node(sheets[0].get("rootTopic"))
    if actual != expected:
        raise ValueError("导图有主题丢失、增加、改名或顺序变动，请检查导出结果")
    modules = actual[1]
    return {
        "modules": len(modules),
        "test_points": sum(len(points) for _, dimensions in modules for _, points in dimensions),
    }


def generate(path: Path, tree: Node) -> dict[str, int]:
    """用 xmindpy 生成并验证归档，通过后写入一个新的输出文件。"""
    from xmindpy import Topic, Workbook

    def build_topic(node: Node) -> Topic:
        """将一棵主题子树转换成 SDK 节点，保留中文标题和分支顺序。"""
        title, children = node
        topic = Topic(title)
        for child in children:
            topic.add(build_topic(child))
        return topic

    workbook = Workbook()
    sheet = workbook.create_sheet(tree[0])
    sheet.root_topic = build_topic(tree)
    with TemporaryDirectory(prefix=".xmind-", dir=path.parent) as scratch:
        draft = Path(scratch) / "map.xmind"
        workbook.save(str(draft))
        result = verify(draft, tree)
        # 在同一文件系统发布已校验的完整归档，且保留目标位置已有的文件。
        os.link(draft, path)
    return result


def main() -> int:
    """读取主题树并执行生成或校验，以 JSON 输出实际模块和测试点数。"""
    parser = argparse.ArgumentParser(description="生成或回读校验测试点 XMind")
    parser.add_argument("command", choices=("generate", "verify"))
    parser.add_argument("outline", type=Path, help="UTF-8 主题树 JSON")
    parser.add_argument("xmind", type=Path, help="待生成或验证的 .xmind 文件")
    args = parser.parse_args()
    if args.xmind.suffix.lower() != ".xmind":
        parser.error("XMind 文件的扩展名必须是 .xmind")

    try:
        tree = read_node(json.loads(args.outline.read_text(encoding="utf-8")))
        result = generate(args.xmind, tree) if args.command == "generate" else verify(args.xmind, tree)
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
