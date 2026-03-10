from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional
import re


def derive_app_name_from_source(source_dir: Path) -> str:
    """
    从源代码目录名推导应用名称，转换为驼峰/帕斯卡命名，例如 AbbCdd。

    示例:
    - "my_app"      -> "MyApp"
    - "my-app"      -> "MyApp"
    - "my app dir"  -> "MyAppDir"
    - "myApp"       -> "MyApp"
    - "myAppDir"    -> "MyAppDir"
    """
    name = source_dir.name.strip()
    if not name:
        return "PyApp"

    # 先统一用空格替换常见分隔符
    separators = ["-", "_", ".", " "]
    for sep in separators:
        name = name.replace(sep, " ")

    # 如果没有空格，尝试按照小写+大写的边界拆分驼峰/帕斯卡命名
    if " " not in name:
        pattern = r"([a-z0-9])([A-Z])"
        name = re.sub(pattern, r"\1 \2", name)

    parts = [p for p in name.split(" ") if p]
    if not parts:
        return "PyApp"

    return "".join(part.capitalize() for part in parts)


@dataclass
class BuildConfig:
    # Source & Output Options
    source_dir: Path
    output_dir: Path
    entry_point: Path

    # Compilation Options
    build_dir: Path = field(default_factory=lambda: Path("build_temp"))
    include_subfolders: bool = True
    exclude_files: List[str] = field(
        default_factory=lambda: ["setup.py", "test_*.py", "conftest.py"]
    )

    # Stage toggles
    enable_compile_pyd: bool = True
    enable_pyinstaller: bool = True
    enable_installer: bool = True

    # Compilation behavior fine-grain options
    compile_entry_point: bool = True
    compile_init_files: bool = False

    # Packaging Options
    conda_env: Optional[str] = None
    app_name: str = "PyApp"
    app_version: str = "1.0.0"
    app_icon: Optional[Path] = None

    # PyInstaller basic options
    pyinstaller_onefile: bool = True  # True -> onefile, False -> onedir
    pyinstaller_console: bool = False  # False -> windowed GUI by default
    pyinstaller_clean: bool = True  # True -> use --clean to clear cache

    # Inno Setup Options
    dist_dir: Path = field(default_factory=lambda: Path("dist"))
    include_vcredist: bool = True  # include VC++ redistributable logic in installer
    inno_setup_path: str = r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"

    def __post_init__(self):
        # Convert string paths to Path objects if they are not already
        self.source_dir = Path(self.source_dir).resolve()
        self.output_dir = Path(self.output_dir).resolve()
        self.entry_point = Path(self.entry_point).resolve()
        self.build_dir = Path(self.build_dir).resolve()

        if not self.build_dir.is_absolute():
            self.build_dir = self.source_dir.parent / self.build_dir

        if not self.dist_dir.is_absolute():
            self.dist_dir = self.source_dir.parent / "dist"

        if self.app_icon:
            self.app_icon = Path(self.app_icon).resolve()
