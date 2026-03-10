## pyd_builder

`pyd_builder` 是一个用于 **自动化构建 Windows Python 桌面应用** 的小型工具包。  
它将常见的发布流程串联成一条完整流水线：

- 扫描源码目录
- 将 `.py` 编译为 `.pyd`
- 使用 PyInstaller 打包为独立可执行程序
- 使用 Inno Setup 生成安装程序（`setup.exe`）

通过统一的配置和一条命令，你可以从源码快速产出可分发的安装包。

---

### 特性

- **一站式流水线**：`Scanner -> Compiler -> Bundler -> InnoManager`，避免到处写脚本拼流程。
- **模块化组件**：各阶段通过类（如 `Bundler`、`Compiler`、`InnoManager` 等）实现，方便扩展或替换。
- **依赖检查**：在构建前检查关键依赖（如编译环境、PyInstaller、Inno Setup 等），提前失败而不是半途报错。
- **灵活配置**：通过 `BuildConfig` 控制是否启用编译 PYD、PyInstaller 打包、安装包构建等阶段。

---

### 安装

当前项目主要以源码形式使用，将仓库克隆到本地后，在你的工程中以 **本地包** 或 **子模块** 的方式引入即可：

```bash
git clone <your-repo-url>
cd py-compiler
```

如果你采用虚拟环境或作为独立包使用，可根据自己的项目结构，将 `pyd_builder` 添加到 `PYTHONPATH` 或放入你的项目包目录下。

---

### 快速上手

`pyd_builder` 的核心入口是 `WorkflowController`，用于串联完整构建流程。  
你需要准备一个 `BuildConfig` 配置对象，然后运行：

```python
from pyd_builder.workflow import WorkflowController
from pyd_builder.utils.config import BuildConfig


config = BuildConfig(
    app_name="MyApp",
    app_version="1.0.0",
    source_dir="path/to/your/source",   # 源码目录
    dist_dir="dist",                    # 输出目录
    build_dir="build",                  # 中间构建产物目录
    enable_compile_pyd=True,            # 是否编译为 PYD
    enable_pyinstaller=True,           # 是否进行 PyInstaller 打包
    enable_installer=True,             # 是否生成安装程序
    # 其他配置项视你的 BuildConfig 定义而定
)

workflow = WorkflowController(config)
success = workflow.run()

if success:
    print("Build workflow completed successfully!")
else:
    print("Build workflow failed.")
```

> 提示：  
> - 若只想编译 `.pyd`，可以只开启 `enable_compile_pyd`。  
> - 若已有可执行程序，只想做安装包，则只开启 `enable_installer`。  
> - 三个阶段可以根据你的实际需求任意组合。

---

### 工作流程说明

`WorkflowController.run()` 内部的大致步骤如下：

1. **检查配置**  
   - 若三种构建阶段都未开启，会直接返回失败。
2. **环境依赖检查**  
   - 调用 `check_all_dependencies`，比如检查编译环境、PyInstaller、Inno Setup 是否可用等。
3. **扫描与编译（可选）**  
   - 使用 `Scanner` 扫描源码目录，准备需要编译的 `.py` 文件列表。  
   - 使用 `Compiler` 将这些文件编译为 `.pyd`，失败会终止整个流程。
4. **PyInstaller 打包（可选）**  
   - 使用 `Bundler` 将应用打包为独立可执行程序。
5. **安装包构建（可选）**  
   - 使用 `InnoManager` 基于 Inno Setup 生成最终的安装包。
6. **输出路径提示**  
   - 根据开启的阶段，在日志中输出最终可执行程序或安装包所在目录。

---

### 日志与调试

`pyd_builder` 内部使用 `logger` 记录各个阶段的详细日志，包括：

- 当前执行的构建步骤
- 依赖检查结果
- 每个阶段是否成功
- 最终产物的输出位置

如果构建失败，优先查看日志输出的信息，有助于快速定位问题（如依赖缺失、配置错误、编译失败等）。

---

### 依赖与前置条件

具体依赖取决于你的 `BuildConfig` 配置及实际实现，但通常包括：

- 已安装的 **Python**（及对应的 C 编译环境，用于生成 `.pyd`）
- **PyInstaller**（启用打包阶段时）
- **Inno Setup**（启用安装包构建阶段时，需在 Windows 上可用）

建议在第一次运行前，先确认：

- 在命令行可以直接执行 `pyinstaller`（若使用）  
- 在命令行可以调用 Inno Setup 编译器（如 `ISCC.exe` 在 PATH 中，若使用安装包功能）

---

### 版本信息

当前包版本：`1.0.0`（同 `pyd_builder.__version__`）。

---

### 未来规划 / TODO

- **更多平台支持**：当前主要面向 Windows 平台的桌面应用构建，后续可考虑对其他平台的适配方案。  
- **命令行入口**：提供 `pyd-builder` 的 CLI 工具，支持通过命令行参数直接触发构建。  
- **示例工程**：补充完整的示例项目与典型配置模板，方便快速复制使用。

欢迎在 GitHub 上提出 Issue / PR，一起完善这个构建工具。

