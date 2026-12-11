# XMind 导出与回读

## 准备导出数据

在临时目录写入 UTF-8 JSON，每个主题用 `title` 表示。标题用单行，按业务路径排列分支。根主题至少包含一个子节点。中间节点用非空 `children` 数组表达业务层级，测试点为叶子。同一父节点下使用不同的标题，不同父节点下可使用相同的操作或结果标题。

```json
{
  "title": "会议室预约",
  "children": [
    {
      "title": "预约时长",
      "children": [
        {
          "title": "最长 120 分钟",
          "children": [{"title": "预约 121 分钟，提示超过最长时长"}]
        }
      ]
    },
    {"title": "没有可用时段时，显示「暂无可用时段」"}
  ]
}
```

## 使用官方工具

如果 `xmind-file` 已安装并可用，读取其本地文档。`xmind` 已安装时运行 `xmind auth status` 检查会话。用 [Xmind 官方 CLI](https://xmind.com/user-guide/xmind-cli) 的 Markdown 语法建立同样的主题树。选用保留完整层级的免费右向逻辑图，附加参数以 `xmind create --help` 和已安装的官方 Skill 说明为准。

```bash
xmind create --from-markdown <主题树.md> -o <输出.xmind>
xmind validate <输出.xmind> --quiet
```

账号未登录、当前选项需消耗积分、CLI 无法输出右向逻辑图或回读发现主题树不一致时，改用下面的 Python 路径。导出使用本地文件工具。

## 使用 xmindpy

在本技能目录中运行以下命令，需要 Python 3.10 或更新版本。脚本使用右向逻辑图并内嵌配色。系统已安装 `xmindpy` 时可直接运行第一条。使用 `uv` 时按第二条隔离加载依赖，或用临时 Python 虚拟环境安装 [xmindpy](https://pypi.org/project/xmindpy/)。两条生成命令任选一条。

```bash
python3 scripts/export_xmind.py generate <主题树.json> <输出.xmind>
uv run --with 'xmindpy==0.1.0' python3 scripts/export_xmind.py generate <主题树.json> <输出.xmind>
```

## 核对文件

无论使用哪种生成方式，都用以下命令回读 `content.json`，核对全部层级、标题及顺序。新产物传 `--require-logic-right` 检查右向逻辑图，旧版技能产物可省略该选项。`verify` 只需要 Python 标准库。最终答复采用命令打印的 `modules` 和 `test_points`。根节点下有子分支的主题各计为一个模块。直接挂在根节点的叶子计为测试点。若根节点下全是叶子，把根节点计为一个模块。验证成功后再交付。

```bash
python3 scripts/export_xmind.py verify <主题树.json> <输出.xmind> --require-logic-right
```
