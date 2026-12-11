# XMind 导出与回读

## 准备导出数据

在临时目录写入 UTF-8 JSON，每个主题用 `title` 表示。四层依次为根主题、功能模块、测试维度、测试点。标题用单行，按 PRD 顺序排列功能模块。中间节点都有非空 `children` 数组，测试点为叶子。在同一父节点下使用不同的标题，以免统计重复。维度标题沿用技能正文。

```json
{
  "title": "发票申请 — 测试点",
  "children": [
    {
      "title": "填写抬头",
      "children": [
        {
          "title": "边界值",
          "children": [{"title": "输入 50 字抬头，保存成功"}]
        }
      ]
    }
  ]
}
```

## 使用官方工具

如果 `xmind-file` 已安装并可用，读取其本地文档。`xmind` 已安装时运行 `xmind auth status` 检查会话。用 [Xmind 官方 CLI](https://xmind.com/user-guide/xmind-cli) 的 Markdown 语法建立同样的四层树。使用支持完整层级的免费选项，附加参数以 `xmind create --help` 和已安装的官方 Skill 说明为准。

```bash
xmind create --from-markdown <主题树.md> -o <输出.xmind>
xmind validate <输出.xmind> --quiet
```

账号未登录、当前选项需消耗积分、CLI 不可用或回读发现主题树不一致时，改用下面的 Python 路径。导出使用本地文件工具。

## 使用 xmindpy

在本技能目录中运行以下命令，需要 Python 3.10 或更新版本。系统已安装 `xmindpy` 时可直接运行第一条。使用 `uv` 时按第二条隔离加载依赖，或用临时 Python 虚拟环境安装 [xmindpy](https://pypi.org/project/xmindpy/)。两条生成命令任选一条。

```bash
python3 scripts/export_xmind.py generate <主题树.json> <输出.xmind>
uv run --with 'xmindpy==0.1.0' python3 scripts/export_xmind.py generate <主题树.json> <输出.xmind>
```

## 核对文件

无论使用哪种生成方式，都用以下命令回读 `content.json` 的根主题、模块、维度和测试点，核对标题及顺序。`verify` 只需要 Python 标准库。最终答复采用命令打印的 `modules` 和 `test_points`。失败时根据错误修正输出，验证成功后再交付。

```bash
python3 scripts/export_xmind.py verify <主题树.json> <输出.xmind>
```
