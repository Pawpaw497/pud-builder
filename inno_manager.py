import subprocess
from pathlib import Path

from .utils.config import BuildConfig
from .utils.logger import logger


class InnoManager:
    """
    Manages the creation of Windows installers using Inno Setup.
    Generates .iss scripts dynamically and runs ISCC.
    """

    def __init__(self, config: BuildConfig):
        self.config = config

    def build_installer(self) -> bool:
        """
        Creates the .iss script and builds the setup program.
        """
        app_dist_dir = self.config.dist_dir / self.config.app_name

        if not app_dist_dir.exists():
            logger.error(
                f"Application directory not found at {app_dist_dir}. Cannot build installer.")
            return False

        logger.info("Generating Inno Setup script...")
        iss_content = self._generate_iss_content(app_dist_dir)
        iss_path = self.config.dist_dir / f"{self.config.app_name}_setup.iss"

        try:
            iss_path.write_text(iss_content, encoding='utf-8')

            # Execute ISCC
            logger.info("Running Inno Setup Compiler...")
            cmd = f'"{self.config.inno_setup_path}" "{iss_path}"'

            process = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True
            )

            if process.returncode != 0:
                logger.error(
                    f"Inno Setup Compiler failed:\n{process.stderr}\n{process.stdout}")
                return False

            logger.info(
                f"Installer generated successfully in {self.config.dist_dir}\\Output")
            return True

        except Exception as e:
            logger.error(f"Failed to build installer: {e}")
            return False

    def _generate_iss_content(self, app_dist_dir: Path) -> str:
        """
        Generates the Inno Setup script content.
        Includes VC++ redist logic to handle the environment de-dependency requirement.
        """
        app_name = self.config.app_name
        app_version = self.config.app_version
        exe_name = f"{app_name}.exe"

        # Path strings for Inno
        dist_dir_str = str(app_dist_dir).replace("\\", "\\\\")
        setup_output_dir = str(self.config.dist_dir / "Output").replace(
            "\\", "\\\\"
        )
        icon_str = (
            f"SetupIconFile={str(self.config.app_icon)}\n"
            if self.config.app_icon
            else ""
        )

        # VCRedist logic
        # For a truly zero-dependency install, we typically deploy vcredist_x64.exe or package standard DLLs.
        # PyInstaller usually captures vcruntime140.dll, but sometimes the full redist is safer.
        # Here we add optional run configuration if include_vcredist is specified.
        # We assume the user has placed a `vcredist_x64.exe` in the source dir if needed, or we rely on PyInstaller.
        # This is a standard .iss script.

        # Optional VC++ redistributable support. If enabled, we ship
        # the bundled resource at pyd_builder/resources/vcredist_x64.exe.
        vcredist_files_section = ""
        vcredist_run_section = ""
        if self.config.include_vcredist:
            # 资源文件位于包内: pyd_builder/resources/vcredist_x64.exe
            vcredist_path = (
                Path(__file__).resolve().parent
                / "resources"
                / "vcredist_x64.exe"
            )
            vcredist_path_str = str(vcredist_path).replace("\\", "\\\\")
            # Real newline at the end so Inno gets a separate [Files] entry
            vcredist_files_section = (
                f'Source: "{vcredist_path_str}"; DestDir: "{{tmp}}"; '
                f"Flags: ignoreversion\n"
            )
            # Real newline at the end so the next Filename starts on its own line
            vcredist_run_section = (
                'Filename: "{tmp}\\vcredist_x64.exe"; Description: '
                '"Install Microsoft Visual C++ Redistributable"; '
                "Flags: waituntilterminated runascurrentuser skipifsilent\n"
            )

        script = f"""
[Setup]
AppName={app_name}
AppVersion={app_version}
DefaultDirName={{autopf}}\\{app_name}
DefaultGroupName={app_name}
OutputDir={setup_output_dir}
OutputBaseFilename={app_name}_Setup_v{app_version}
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
DisableProgramGroupPage=yes
{icon_str}

[Files]
; Main executable and dependencies
Source: "{dist_dir_str}\\*"; DestDir: "{{app}}"; Flags: ignoreversion recursesubdirs createallsubdirs
{vcredist_files_section}

[Icons]
Name: "{{autoprograms}}\\{app_name}"; Filename: "{{app}}\\{exe_name}"
Name: "{{autodesktop}}\\{app_name}"; Filename: "{{app}}\\{exe_name}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop icon"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
{vcredist_run_section}Filename: "{{app}}\\{exe_name}"; Description: "Launch {app_name}"; Flags: nowait postinstall skipifsilent
"""
        return script.strip()
