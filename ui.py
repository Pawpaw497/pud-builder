# pyd_builder UI script
import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox,
                               QComboBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QMessageBox,
                               QPushButton, QRadioButton, QTextEdit,
                               QVBoxLayout, QWidget)

from pyd_builder.utils.config import BuildConfig, derive_app_name_from_source
from pyd_builder.utils.logger import logger
from pyd_builder.workflow import WorkflowController

VERSION_INFO = 'Python pack --V2026Feb (pyd_builder UI)'


class LogEmitter(QObject):
    log_signal = Signal(str)


class EmittingHandler(logging.Handler):
    """
    Custom logging handler that emits records via a Qt Signal.
    """
    def __init__(self):
        super().__init__()
        self.emitter = LogEmitter()

    def emit(self, record):
        msg = self.format(record)
        self.emitter.log_signal.emit(msg)


class BuildThread(QThread):
    finished_signal = Signal(bool)

    def __init__(self, config: BuildConfig):
        super().__init__()
        self.config = config

    def run(self):
        try:
            controller = WorkflowController(self.config)
            success = controller.run()
            self.finished_signal.emit(success)
        except Exception as e:
            logger.error(
                f"Unexpected error in build thread: {e}", exc_info=True)
            self.finished_signal.emit(False)


class PyBuilderGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(VERSION_INFO)
        self.setWindowIcon(QIcon('icon/icon1.ico'))
        self.setGeometry(100, 100, 900, 700)

        # Main Layout
        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        main_layout.setSpacing(5)

        # 1. Source and Entry Point
        source_group = QGroupBox('Source Configuration')
        source_layout = QVBoxLayout()

        # Source Dir
        dir_layout = QHBoxLayout()
        self.source_dir_edit = QLineEdit()
        self.source_dir_edit.setPlaceholderText(
            'Select source directory containing Python files')
        self.source_dir_btn = QPushButton('Browse...')
        self.source_dir_btn.clicked.connect(self.browse_source_dir)
        dir_layout.addWidget(QLabel("Source Directory:"))
        dir_layout.addWidget(self.source_dir_edit)
        dir_layout.addWidget(self.source_dir_btn)
        source_layout.addLayout(dir_layout)

        # Entry Point
        entry_layout = QHBoxLayout()
        self.entry_point_edit = QLineEdit()
        self.entry_point_edit.setPlaceholderText(
            'Select main entry point (e.g. main.py)')
        self.entry_point_btn = QPushButton('Browse...')
        self.entry_point_btn.clicked.connect(self.browse_entry_point)
        entry_layout.addWidget(QLabel("Entry Point:"))
        entry_layout.addWidget(self.entry_point_edit)
        entry_layout.addWidget(self.entry_point_btn)
        source_layout.addLayout(entry_layout)

        source_group.setLayout(source_layout)
        main_layout.addWidget(source_group)

        # 2. App Information
        app_group = QGroupBox('App Information')
        app_layout = QHBoxLayout()

        app_layout.addWidget(QLabel("App Name:"))
        self.app_name_edit = QLineEdit("MyPyApp")
        # 标记 App Name 是否由程序自动推导
        self._app_name_auto = True
        self.app_name_edit.textEdited.connect(self.on_app_name_edited)
        app_layout.addWidget(self.app_name_edit)

        app_layout.addWidget(QLabel("App Version:"))
        self.app_version_edit = QLineEdit("1.0.0")
        app_layout.addWidget(self.app_version_edit)

        app_layout.addWidget(QLabel("Icon File:"))
        self.icon_edit = QLineEdit()
        self.icon_edit.setPlaceholderText('Optional .ico path')
        self.icon_btn = QPushButton('Browse...')
        self.icon_btn.clicked.connect(self.browse_icon)
        app_layout.addWidget(self.icon_edit)
        app_layout.addWidget(self.icon_btn)

        app_group.setLayout(app_layout)
        main_layout.addWidget(app_group)

        # 3. Environment & Output Configuration
        env_group = QGroupBox("Environment & Output")
        env_layout = QHBoxLayout()

        # Python / Conda environment selection
        env_layout.addWidget(QLabel("Python Env:"))
        self.python_env_combo = QComboBox()
        self.python_env_combo.setEditable(True)
        self.python_env_combo.setMinimumWidth(200)
        env_layout.addWidget(self.python_env_combo)

        self.refresh_env_btn = QPushButton("Refresh")
        self.refresh_env_btn.clicked.connect(self.refresh_python_envs)
        env_layout.addWidget(self.refresh_env_btn)

        # Output directory selection
        env_layout.addWidget(QLabel("Output Dir:"))
        self.output_dir_edit = QLineEdit()
        self.output_dir_edit.setPlaceholderText("自动：<Source>/output")
        # 标记输出目录是否由程序自动推导
        self._output_dir_auto = True
        self.output_dir_edit.textEdited.connect(self.on_output_dir_edited)
        self.output_dir_btn = QPushButton("Browse...")
        self.output_dir_btn.clicked.connect(self.browse_output_dir)
        env_layout.addWidget(self.output_dir_edit)
        env_layout.addWidget(self.output_dir_btn)

        env_group.setLayout(env_layout)
        main_layout.addWidget(env_group)

        # Initialize python env list after widgets are created
        self.refresh_python_envs()

        # 4. Build Options & Inno Setup
        build_layout = QVBoxLayout()

        # 4.1 Stage toggles
        stages_layout = QHBoxLayout()
        self.enable_compile_pyd_check = QCheckBox("Compile to PYD")
        self.enable_compile_pyd_check.setChecked(True)
        stages_layout.addWidget(self.enable_compile_pyd_check)

        self.enable_pyinstaller_check = QCheckBox("PyInstaller Bundle")
        self.enable_pyinstaller_check.setChecked(True)
        stages_layout.addWidget(self.enable_pyinstaller_check)

        self.enable_installer_check = QCheckBox("Inno Installer")
        self.enable_installer_check.setChecked(True)
        stages_layout.addWidget(self.enable_installer_check)

        build_layout.addLayout(stages_layout)

        # 4.2 Build behavior options
        behavior_layout = QHBoxLayout()
        self.include_subfolders_check = QCheckBox("Process Subdirectories")
        self.include_subfolders_check.setChecked(True)
        behavior_layout.addWidget(self.include_subfolders_check)

        self.compile_entry_point_check = QCheckBox("Compile Entry Point")
        self.compile_entry_point_check.setChecked(True)
        behavior_layout.addWidget(self.compile_entry_point_check)

        self.compile_init_files_check = QCheckBox("Compile __init__.py")
        self.compile_init_files_check.setChecked(False)
        behavior_layout.addWidget(self.compile_init_files_check)

        build_layout.addLayout(behavior_layout)

        # 4.3 Inno Setup path & VC++ redist
        inno_layout = QHBoxLayout()
        self.inno_path_edit = QLineEdit(
            r"C:\\Program Files (x86)\\Inno Setup 6\\ISCC.exe"
        )
        inno_layout.addWidget(QLabel("ISCC.exe Path:"))
        inno_layout.addWidget(self.inno_path_edit)

        self.inno_browse_btn = QPushButton("Browse...")
        self.inno_browse_btn.clicked.connect(self.browse_inno_path)
        inno_layout.addWidget(self.inno_browse_btn)

        self.include_vcredist_check = QCheckBox("Include VC++ Redistributable")
        self.include_vcredist_check.setChecked(True)
        inno_layout.addWidget(self.include_vcredist_check)

        build_layout.addLayout(inno_layout)

        # 4.4 Build button
        self.build_btn = QPushButton("Start Build Process")
        self.build_btn.setStyleSheet(
            "background-color: #2e7d32; color: white; font-weight: bold; padding: 10px;"
        )
        self.build_btn.clicked.connect(self.start_build)
        build_layout.addWidget(self.build_btn)

        # 4.5 PyInstaller options (moved from tab to main page)
        py_basic_group = QGroupBox("PyInstaller 基本选项")
        py_basic_layout = QVBoxLayout()

        mode_layout = QHBoxLayout()
        mode_layout.addWidget(QLabel("打包模式:"))
        self.pyinstaller_mode_onefile_radio = QRadioButton("单文件 (--onefile)")
        self.pyinstaller_mode_onedir_radio = QRadioButton("目录 (--onedir)")
        self.pyinstaller_mode_group = QButtonGroup(self)
        self.pyinstaller_mode_group.addButton(self.pyinstaller_mode_onefile_radio)
        self.pyinstaller_mode_group.addButton(self.pyinstaller_mode_onedir_radio)
        self.pyinstaller_mode_onefile_radio.setChecked(True)
        mode_layout.addWidget(self.pyinstaller_mode_onefile_radio)
        mode_layout.addWidget(self.pyinstaller_mode_onedir_radio)
        mode_layout.addStretch(1)
        py_basic_layout.addLayout(mode_layout)

        clean_layout = QHBoxLayout()
        clean_layout.addWidget(QLabel("清理缓存/旧文件:"))
        self.pyinstaller_clean_yes_radio = QRadioButton("是 (--clean)")
        self.pyinstaller_clean_no_radio = QRadioButton("否")
        self.pyinstaller_clean_group = QButtonGroup(self)
        self.pyinstaller_clean_group.addButton(self.pyinstaller_clean_yes_radio)
        self.pyinstaller_clean_group.addButton(self.pyinstaller_clean_no_radio)
        self.pyinstaller_clean_yes_radio.setChecked(True)
        clean_layout.addWidget(self.pyinstaller_clean_yes_radio)
        clean_layout.addWidget(self.pyinstaller_clean_no_radio)
        clean_layout.addStretch(1)
        py_basic_layout.addLayout(clean_layout)

        console_layout = QHBoxLayout()
        console_layout.addWidget(QLabel("终端窗口:"))
        self.pyinstaller_console_show_radio = QRadioButton("显示终端 (--console)")
        self.pyinstaller_console_hide_radio = QRadioButton("隐藏终端 (GUI)")
        self.pyinstaller_console_group = QButtonGroup(self)
        self.pyinstaller_console_group.addButton(self.pyinstaller_console_show_radio)
        self.pyinstaller_console_group.addButton(self.pyinstaller_console_hide_radio)
        self.pyinstaller_console_hide_radio.setChecked(True)
        console_layout.addWidget(self.pyinstaller_console_show_radio)
        console_layout.addWidget(self.pyinstaller_console_hide_radio)
        console_layout.addStretch(1)
        py_basic_layout.addLayout(console_layout)

        py_basic_group.setLayout(py_basic_layout)
        build_layout.addWidget(py_basic_group)

        main_layout.addLayout(build_layout)

        # 5. Log Output
        log_group = QGroupBox('Build Logs')
        log_layout = QVBoxLayout()
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        font = QFont('Courier New', 10)
        self.log_edit.setFont(font)
        self.log_edit.setStyleSheet(
            "background-color: #000000; color: #ffffff;")
        log_layout.addWidget(self.log_edit)
        log_group.setLayout(log_layout)
        main_layout.addWidget(log_group)

        self.setCentralWidget(main_widget)
        self.setup_logging()

        # Load persisted settings (such as Inno Setup path)
        self.load_persisted_settings()

        # Try to auto-detect Inno Setup on startup
        self.auto_detect_inno_setup()

    def setup_logging(self):
        # Configure the custom handler
        self.log_handler = EmittingHandler()
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - %(message)s', datefmt='%H:%M:%S')
        self.log_handler.setFormatter(formatter)
        self.log_handler.emitter.log_signal.connect(self.append_log)

        # Add to the global logger
        logger.addHandler(self.log_handler)
        logger.setLevel(logging.DEBUG)

    def _config_file_path(self) -> Path:
        """
        Returns the path to the config file.

        - 在源码运行（非打包）时：放在项目根目录，便于版本控制 / 调试。
        - 在打包为 exe 后：放在当前用户目录下（~/.pyd_builder_config.json）。
        """
        # 打包后（PyInstaller 等）通常会在 sys.frozen 标记下运行
        if getattr(sys, "frozen", False):
            return Path.home() / ".pyd_builder_config.json"

        # 源码运行：ui.py 位于 <project_root>/pyd_builder/ui.py
        project_root = Path(__file__).resolve().parent.parent
        return project_root / ".pyd_builder_config.json"

    def load_persisted_settings(self):
        """
        Load persisted settings from the default config file, if available.
        """
        cfg_path = self._config_file_path()
        if not cfg_path.exists():
            return

        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"Failed to read config file {cfg_path}: {e}")
            return

        # Inno Setup 路径
        inno_path = data.get("inno_setup_path")
        if inno_path:
            self.inno_path_edit.setText(inno_path)

        # 构建阶段开关
        enable_compile_pyd = data.get("enable_compile_pyd")
        if isinstance(enable_compile_pyd, bool):
            self.enable_compile_pyd_check.setChecked(enable_compile_pyd)

        enable_pyinstaller = data.get("enable_pyinstaller")
        if isinstance(enable_pyinstaller, bool):
            self.enable_pyinstaller_check.setChecked(enable_pyinstaller)

        enable_installer = data.get("enable_installer")
        if isinstance(enable_installer, bool):
            self.enable_installer_check.setChecked(enable_installer)

        # 构建行为选项
        include_subfolders = data.get("include_subfolders")
        if isinstance(include_subfolders, bool):
            self.include_subfolders_check.setChecked(include_subfolders)

        compile_entry_point = data.get("compile_entry_point")
        if isinstance(compile_entry_point, bool):
            self.compile_entry_point_check.setChecked(compile_entry_point)

        compile_init_files = data.get("compile_init_files")
        if isinstance(compile_init_files, bool):
            self.compile_init_files_check.setChecked(compile_init_files)

        # VC++ 组件
        include_vcredist = data.get("include_vcredist")
        if isinstance(include_vcredist, bool):
            self.include_vcredist_check.setChecked(include_vcredist)

        # PyInstaller 模式与终端窗口
        py_onefile = data.get("pyinstaller_onefile")
        if isinstance(py_onefile, bool):
            if py_onefile:
                self.pyinstaller_mode_onefile_radio.setChecked(True)
            else:
                self.pyinstaller_mode_onedir_radio.setChecked(True)

        py_console = data.get("pyinstaller_console")
        if isinstance(py_console, bool):
            if py_console:
                self.pyinstaller_console_show_radio.setChecked(True)
            else:
                self.pyinstaller_console_hide_radio.setChecked(True)

        py_clean = data.get("pyinstaller_clean")
        if isinstance(py_clean, bool):
            if py_clean:
                self.pyinstaller_clean_yes_radio.setChecked(True)
            else:
                self.pyinstaller_clean_no_radio.setChecked(True)

    def save_persisted_settings(self):
        """
        将当前界面中的构建相关选项保存到默认配置文件，用于下次启动时恢复。
        """
        cfg_path = self._config_file_path()
        data = {}
        if cfg_path.exists():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
            except Exception:
                data = {}

        # Inno Setup 路径
        data["inno_setup_path"] = self.inno_path_edit.text().strip()

        # 构建阶段开关
        data["enable_compile_pyd"] = self.enable_compile_pyd_check.isChecked()
        data["enable_pyinstaller"] = self.enable_pyinstaller_check.isChecked()
        data["enable_installer"] = self.enable_installer_check.isChecked()

        # 构建行为选项
        data["include_subfolders"] = self.include_subfolders_check.isChecked()
        data["compile_entry_point"] = self.compile_entry_point_check.isChecked()
        data["compile_init_files"] = self.compile_init_files_check.isChecked()

        # VC++ 组件
        data["include_vcredist"] = self.include_vcredist_check.isChecked()

        # PyInstaller 模式与终端窗口
        data["pyinstaller_onefile"] = self.pyinstaller_mode_onefile_radio.isChecked()
        data["pyinstaller_console"] = self.pyinstaller_console_show_radio.isChecked()
        data["pyinstaller_clean"] = self.pyinstaller_clean_yes_radio.isChecked()

        try:
            cfg_path.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception as e:
            logger.warning(f"Failed to write config file {cfg_path}: {e}")

    def on_app_name_edited(self, _text: str):
        """
        当用户手动编辑 App Name 时，关闭自动跟随源目录的模式。
        """
        self._app_name_auto = False

    def on_output_dir_edited(self, _text: str):
        """
        当用户手动编辑 Output Dir 时，关闭自动跟随源目录的模式。
        """
        self._output_dir_auto = False

    def append_log(self, msg):
        self.log_edit.append(msg)
        # Scroll to bottom
        scrollbar = self.log_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def browse_source_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, 'Select Source Directory')
        if folder:
            self.source_dir_edit.setText(folder)
            # Auto-fill App Name from source folder when in auto mode
            current_app_name = self.app_name_edit.text().strip()
            # 如果用户把名字清空，也视为回到自动模式
            if not current_app_name:
                self._app_name_auto = True

            if self._app_name_auto or current_app_name == "MyPyApp":
                auto_name = derive_app_name_from_source(Path(folder))
                self.app_name_edit.setText(auto_name)
                self._app_name_auto = True

            # 自动设置输出目录为 <Source>/output（仅在自动模式时）
            current_output = self.output_dir_edit.text().strip()
            if not current_output:
                self._output_dir_auto = True
            if self._output_dir_auto:
                self.output_dir_edit.setText(
                    str(Path(folder) / "output")
                )

    def browse_entry_point(self):
        file, _ = QFileDialog.getOpenFileName(
            self, 'Select Entry Point', filter="Python Files (*.py)")
        if file:
            self.entry_point_edit.setText(file)

    def browse_icon(self):
        file, _ = QFileDialog.getOpenFileName(
            self, 'Select Icon', filter="Icon Files (*.ico)")
        if file:
            self.icon_edit.setText(file)

    def browse_output_dir(self):
        folder = QFileDialog.getExistingDirectory(
            self, 'Select Output Directory')
        if folder:
            self.output_dir_edit.setText(folder)

    def browse_inno_path(self):
        file, _ = QFileDialog.getOpenFileName(
            self,
            'Select ISCC.exe',
            filter="ISCC.exe (ISCC.exe);;Executable Files (*.exe);;All Files (*.*)",
        )
        if file:
            self.inno_path_edit.setText(file)

    def refresh_python_envs(self):
        """
        Scan local Python/Conda environments and populate the combo box.

        - First option is always '(Current Python)' which means use the
          currently running interpreter (no conda run wrapper).
        - If conda is available, we append all environments discovered by
          `conda env list --json`, and store the env *name* as userData
          so backend can continue to use `conda run -n <name>`.
        """
        self.python_env_combo.blockSignals(True)
        self.python_env_combo.clear()

        # Current interpreter option
        current_label = f"(Current Python) {sys.executable}"
        self.python_env_combo.addItem(current_label, userData=None)

        # Try to read conda environments
        try:
            result = subprocess.run(
                ["conda", "env", "list", "--json"],
                capture_output=True,
                text=True,
                shell=False,
            )
            if result.returncode == 0 and result.stdout:
                data = json.loads(result.stdout)
                prefixes = data.get("envs", [])
                for prefix in prefixes:
                    name = os.path.basename(prefix.rstrip("\\/")) or "base"
                    label = f"conda: {name} ({prefix})"
                    self.python_env_combo.addItem(label, userData=name)
            else:
                logger.warning(
                    "Could not list conda environments. "
                    "Proceeding with current Python only."
                )
        except Exception as e:
            logger.warning(f"Error while scanning conda environments: {e}")

        self.python_env_combo.setCurrentIndex(0)
        self.python_env_combo.blockSignals(False)

    def auto_detect_inno_setup(self):
        """
        Try to automatically detect Inno Setup Compiler installation and
        populate the ISCC.exe path field if possible.
        """
        current_path = self.inno_path_edit.text().strip()
        # If the current value already points to a valid file, keep it
        if current_path and os.path.exists(current_path):
            return

        # Common default installation locations
        candidate_paths = [
            r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
            r"C:\Program Files\Inno Setup 6\ISCC.exe",
        ]

        for path in candidate_paths:
            if os.path.exists(path):
                self.inno_path_edit.setText(path)
                return

        # Try to locate ISCC.exe from PATH
        iscc_in_path = shutil.which("ISCC.exe") or shutil.which("iscc")
        if iscc_in_path:
            self.inno_path_edit.setText(iscc_in_path)

    def set_gui_enabled(self, enabled):
        self.source_dir_btn.setEnabled(enabled)
        self.source_dir_edit.setEnabled(enabled)
        self.entry_point_btn.setEnabled(enabled)
        self.entry_point_edit.setEnabled(enabled)
        self.app_name_edit.setEnabled(enabled)
        self.app_version_edit.setEnabled(enabled)
        self.icon_btn.setEnabled(enabled)
        self.icon_edit.setEnabled(enabled)
        self.python_env_combo.setEnabled(enabled)
        self.refresh_env_btn.setEnabled(enabled)
        self.output_dir_btn.setEnabled(enabled)
        self.output_dir_edit.setEnabled(enabled)
        self.inno_path_edit.setEnabled(enabled)
        self.enable_compile_pyd_check.setEnabled(enabled)
        self.enable_pyinstaller_check.setEnabled(enabled)
        self.enable_installer_check.setEnabled(enabled)
        self.include_subfolders_check.setEnabled(enabled)
        self.compile_entry_point_check.setEnabled(enabled)
        self.compile_init_files_check.setEnabled(enabled)
        self.include_vcredist_check.setEnabled(enabled)
        self.inno_browse_btn.setEnabled(enabled)
        self.build_btn.setEnabled(enabled)
        self.pyinstaller_mode_onefile_radio.setEnabled(enabled)
        self.pyinstaller_mode_onedir_radio.setEnabled(enabled)
        self.pyinstaller_console_show_radio.setEnabled(enabled)
        self.pyinstaller_console_hide_radio.setEnabled(enabled)

    def start_build(self):
        source_dir = self.source_dir_edit.text().strip()
        entry_point = self.entry_point_edit.text().strip()

        if not source_dir or not entry_point:
            QMessageBox.warning(self, "Missing Fields",
                                "Source Directory and Entry Point are required.")
            return

        if not os.path.exists(source_dir):
            QMessageBox.warning(self, "Invalid Directory",
                                "Source directory does not exist.")
            return

        if not os.path.exists(entry_point):
            QMessageBox.warning(self, "Invalid File",
                                "Entry point file does not exist.")
            return

        output_dir = self.output_dir_edit.text().strip()
        if not output_dir:
            # 默认输出为源目录下的 output 文件夹
            if source_dir:
                output_dir = str(Path(source_dir) / "output")
            else:
                output_dir = "./output"

        # If App Name is empty, derive it from the source directory name
        app_name = self.app_name_edit.text().strip()
        if not app_name:
            app_name = derive_app_name_from_source(Path(source_dir))

        app_version = self.app_version_edit.text().strip() or "1.0.0"

        # Resolve selected Python/conda environment
        current_index = self.python_env_combo.currentIndex()
        conda_env = self.python_env_combo.itemData(current_index)
        if not conda_env:
            # Fallback to free text in combo box
            text_env = self.python_env_combo.currentText().strip()
            conda_env = text_env or None

        icon_path = self.icon_edit.text().strip() or None
        inno_path = self.inno_path_edit.text().strip()

        pyinstaller_onefile = self.pyinstaller_mode_onefile_radio.isChecked()
        pyinstaller_console = self.pyinstaller_console_show_radio.isChecked()

        try:
            config = BuildConfig(
                source_dir=Path(source_dir).resolve(),
                output_dir=Path(output_dir).resolve(),
                entry_point=Path(entry_point).resolve(),
                app_name=app_name,
                app_version=app_version,
                conda_env=conda_env,
                include_subfolders=self.include_subfolders_check.isChecked(),
                enable_compile_pyd=self.enable_compile_pyd_check.isChecked(),
                enable_pyinstaller=self.enable_pyinstaller_check.isChecked(),
                enable_installer=self.enable_installer_check.isChecked(),
                compile_entry_point=self.compile_entry_point_check.isChecked(),
                compile_init_files=self.compile_init_files_check.isChecked(),
                build_dir=Path(output_dir).resolve() / "build_temp",
                dist_dir=Path(output_dir).resolve() / "dist",
                app_icon=Path(icon_path).resolve() if icon_path else None,
                pyinstaller_onefile=pyinstaller_onefile,
                pyinstaller_console=pyinstaller_console,
                pyinstaller_clean=self.pyinstaller_clean_yes_radio.isChecked(),
                include_vcredist=self.include_vcredist_check.isChecked(),
                inno_setup_path=inno_path
            )
        except Exception as e:
            QMessageBox.critical(self, "Configuration Error",
                                 f"Failed to parse config: {e}")
            return

        # Persist current settings (e.g. Inno Setup path) before starting the build
        self.save_persisted_settings()

        self.set_gui_enabled(False)
        self.log_edit.clear()

        self.build_thread = BuildThread(config)
        self.build_thread.finished_signal.connect(self.on_build_finished)
        self.build_thread.start()

    def on_build_finished(self, success):
        self.set_gui_enabled(True)
        if success:
            QMessageBox.information(
                self, "Build Complete", "Build workflow executed successfully!")
        else:
            QMessageBox.critical(
                self, "Build Failed", "Build workflow failed. Check logs for details.")


def launch_gui():
    app = QApplication(sys.argv)
    window = PyBuilderGUI()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    launch_gui()
