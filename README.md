# 钢材重量计算器 MCP 接口

用自然语言查询本机钢材重量计算器，支持八类型材和窗口回读。仅含接口，需自备兼容的 Windows 程序。

**[下载 MCP 接口包](https://github.com/linyusen03-cmd/Steel-Weight-MCP/releases/download/v1.0.0/Steel-Weight-MCP-v1.0.0-interface.zip)**　·　[版本记录与 SHA-256](https://github.com/linyusen03-cmd/Steel-Weight-MCP/releases/tag/v1.0.0)

**下载前请确认**　包内不含钢材重量.exe、MSCOMCTL.OCX 或其他运行库。接口只操作自备的兼容 VB6 计算器。先在 Windows 桌面上确认该程序能单独启动，并能手动完成一次计算。

## 安装

1. 使用当前登录的交互式 Windows 桌面，准备 Python 3.11 至 3.13、可用的 pip 网络和可信来源的原程序。
2. 解压接口包，在该目录打开 PowerShell，执行下面的命令，把示例路径换为你自己的 EXE。也可将文件命名为「钢材重量.exe」放在脚本旁，直接运行 .\install.ps1。
3. 将生成的 mcp.local.json 内的 steel_weight 条目合并到客户端的 mcpServers。使用其他配置格式时，照抄 command、args 和 env 对应的值。安装脚本不修改现有客户端配置。
4. 重新连接客户端，调用 inspect_steel_calculator。首次看到计算器窗口和图片即表示已接通。

~~~powershell
.\install.ps1 -Calculator "D:\Apps\Steel\钢材重量.exe"
~~~

## 试一句

> 请用钢材重量计算器查 10 号槽钢的每米重量，告诉我实际选中的规格和界面显示的单位。

| 工具 | 用途 |
| --- | --- |
| inspect_steel_calculator | 启动或连接指定路径的程序，返回窗口图、输入控件和规格列表 |
| select_steel_section | 切换 H 型钢、C 型钢、Z 型钢、工字钢、槽钢、角钢、圆钢及圆管、矩形管 |
| choose_steel_option | 按完整标签选择单选项 |
| choose_steel_catalog_item | 使用返回的列表号和条目序号选择规格 |
| fill_steel_inputs | 按控件名填写正数，先核对各尺寸和单位 |
| calculate_steel_section | 触发计算，读取原程序窗口图 |

## 本机联调记录

在新建虚拟环境中接入自备计算器，实测六个接口。槽钢页面可列出并选择规格，圆管页面输入外径 114 mm、壁厚 4 mm 后，原程序窗口返回 10.851 kg/m。此数值只用于核对连接效果。

## 使用限制

只连接与本接口匹配的 ThunderRT6FormDC 窗口。不同版本、DPI 或布局可能改变选项卡位置，切换后先核对截图。找不到窗口时，先检查原程序的 32 位控件依赖和桌面会话。不要从不明来源下载单独的 OCX。

接口不实现重量公式，也不会判断单位。MCP 客户端会收到计算器窗口截图，使用前请确认窗口内容可以共享。不要把本地配置、程序文件或虚拟环境提交到仓库。
