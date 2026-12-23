#!/usr/bin/env python3
"""Put the installer packages together — work order 448 P6 (HD EXTENSION).

    python tools/installer_build.py linux   --work DIR
    python tools/installer_build.py windows --work DIR

`DIR` holds what the package is made of: `engine/<os>/` (from
`tools/engine_build.py`), `python/<os>/` (a portable Python with the wheels of
requirements.txt) and the packaging tool
(`dl/appimagetool`, or Inno Setup in the Wine prefix `wine-inno/`). The result
goes to `DIR/out/`. Nothing here is committed or uploaded. Linux gets an
AppImage, Windows a setup program.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time

TOOLS = os.path.dirname(os.path.abspath(__file__))
TREE = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)

import update  # noqa: E402

APPRUN = """#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export PYTHONDONTWRITEBYTECODE=1
exec "$HERE/python/bin/python3" "$HERE/app/tools/installer_gui.py" --package "$HERE" "$@"
"""

ISS = r'''[Setup]
AppName=OrionLayer
AppVersion={version}
DefaultDirName={{localappdata}}\Programs\OrionLayer
DefaultGroupName=OrionLayer
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={out}
OutputBaseFilename=OrionLayer-Setup-{version}
Compression=lzma2/fast
SolidCompression=no
DisableProgramGroupPage=yes
; a fixed folder: the uninstaller empties app/ and python/ under it
DisableDirPage=yes
UninstallDisplayName=OrionLayer
UsePreviousAppDir=yes

[Files]
Source: "{package}\*"; DestDir: "{{app}}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{{group}}\OrionLayer"; Filename: "{{app}}\python\pythonw.exe"; Parameters: """{{app}}\app\tools\installer_gui.py"" --package ""{{app}}"""; WorkingDir: "{{app}}"
Name: "{{group}}\OrionLayer launcher"; Filename: "{{app}}\python\pythonw.exe"; Parameters: """{{app}}\app\tools\installer_gui.py"" --package ""{{app}}"" --launcher"; WorkingDir: "{{app}}"
Name: "{{group}}\OrionLayer setup"; Filename: "{{app}}\python\pythonw.exe"; Parameters: """{{app}}\app\tools\installer_gui.py"" --package ""{{app}}"" --setup"; WorkingDir: "{{app}}"
Name: "{{userdesktop}}\OrionLayer"; Filename: "{{app}}\python\pythonw.exe"; Parameters: """{{app}}\app\tools\installer_gui.py"" --package ""{{app}}"""; WorkingDir: "{{app}}"

[Run]
Filename: "{{app}}\python\pythonw.exe"; Parameters: """{{app}}\app\tools\installer_gui.py"" --package ""{{app}}"" --setup-only"; Description: "Set up OrionLayer now"; Flags: postinstall waituntilterminated

[UninstallDelete]
Type: filesandordirs; Name: "{{app}}\app"
Type: filesandordirs; Name: "{{app}}\python"
Type: filesandordirs; Name: "{{app}}\engine"
Type: filesandordirs; Name: "{{app}}\update_staged"

[InstallDelete]
; an earlier set-up brought the pictures' zip; it is loaded now
Type: filesandordirs; Name: "{{app}}\packs"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var rc: Integer;
begin
  if CurUninstallStep <> usUninstall then exit;
  if not Exec(ExpandConstant('{{app}}\python\python.exe'),
      ExpandConstant('"{{app}}\app\tools\installer_gui.py" --package "{{app}}" --uninstall'),
      '', SW_HIDE, ewWaitUntilTerminated, rc) or (rc <> 0) then
  begin
    MsgBox('OrionLayer could not be taken out of your game folder. Close the game and uninstall again.', mbError, MB_OK);
    Abort;
  end;
end;
'''


def version(tree=TREE):
    got = subprocess.run(["git", "-C", tree, "log", "-1",
                          "--format=%cd-%h", "--date=format:%Y%m%d"],
                         capture_output=True, text=True)
    ver = got.stdout.strip() or "dev"
    dirty = subprocess.run(["git", "-C", tree, "status", "--porcelain"],
                           capture_output=True, text=True).stdout.strip()
    # a build of uncommitted work must not look like the build before it,
    # or an installed copy would not be renewed
    return f"{ver}-{time.strftime('%H%M')}" if dirty else ver


def tree_files(tree=TREE):
    """The public tree as it stands: tracked and new files, never the
    developer store's links (they are excluded)."""
    got = subprocess.run(["git", "-C", tree, "ls-files", "-z", "--cached",
                          "--others", "--exclude-standard"],
                         capture_output=True, check=True)
    return [f.decode() for f in got.stdout.split(b"\0") if f
            and os.path.isfile(os.path.join(tree, f.decode()))]


def build_number(tree=TREE):
    """The commit's time: a later build has a larger number."""
    got = subprocess.run(["git", "-C", tree, "log", "-1", "--format=%ct"],
                         capture_output=True, text=True)
    return int(got.stdout.strip() or 0)


#: HD EXTENSION installer: the newest glibc the Linux engine may ask for —
#: Ubuntu 24.04's. Built on a newer system it does not start there, and
#: says nothing a player sees (work order 455).
MAX_GLIBC = (2, 39)


def newest_glibc(program):
    """The newest `GLIBC_x.y` a program names, or None."""
    with open(program, "rb") as f:
        found = re.findall(rb"GLIBC_(\d+)\.(\d+)", f.read())
    return max(((int(a), int(b)) for a, b in found), default=None)


def assemble(work, system, package, ver):
    """`package`/{app,engine,python} from the pieces in `work`."""
    if system == "windows" and not os.path.isdir(os.path.join(
            work, "python", system, "Lib", "site-packages", "truststore")):
        raise SystemExit("the Windows Python has no truststore: a fresh "
                         "Windows could not download (tools/winroots.py)")
    if system == "linux":
        need = newest_glibc(os.path.join(work, "engine", system, "orion2re"))
        if need and need > MAX_GLIBC:
            raise SystemExit(f"the Linux engine needs glibc {need[0]}.{need[1]}, "
                             f"more than {MAX_GLIBC[0]}.{MAX_GLIBC[1]}: build it "
                             f"on Ubuntu 24.04 (tools/engine_build.py)")
    for rel in tree_files():
        dst = os.path.join(package, "app", rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(TREE, rel), dst)
    with open(os.path.join(package, "app", "VERSION.txt"), "w",
              encoding="utf-8") as f:
        f.write(ver + "\n")
    engine = os.path.join(work, "engine", system)
    shutil.copytree(engine, os.path.join(package, "engine"),
                    ignore=shutil.ignore_patterns("build"))
    if system == "linux":
        os.chmod(os.path.join(package, "engine", "orion2re"), 0o755)
    # no package carries the pictures: setting up loads them (work orders
    # 450, 451)
    number = build_number()
    update.stamp(os.path.join(package, "app"), number)
    update.stamp(os.path.join(package, "engine"), number)
    shutil.copytree(os.path.join(work, "python", system),
                    os.path.join(package, "python"), symlinks=True,
                    ignore=shutil.ignore_patterns("__pycache__"))


def build(system, work, run=subprocess.run):
    ver = version()
    package = os.path.join(work, "stage", f"{system}-{ver}")
    if os.path.exists(package):
        print(f"{package} is there from an earlier build; move it away first")
        return 1
    out = os.path.join(work, "out")
    os.makedirs(out, exist_ok=True)
    assemble(work, system, package, ver)
    if system == "linux":
        apprun = os.path.join(package, "AppRun")
        with open(apprun, "w", encoding="utf-8") as f:
            f.write(APPRUN)
        os.chmod(apprun, 0o755)
        with open(os.path.join(package, "orionlayer.desktop"), "w",
                  encoding="utf-8") as f:
            f.write("[Desktop Entry]\nType=Application\nName=OrionLayer\n"
                    "Exec=AppRun\nIcon=orionlayer\nCategories=Game;\n")
        shutil.copyfile(os.path.join(work, "dl", "orionlayer.png"),
                        os.path.join(package, "orionlayer.png"))
        target = os.path.join(out, f"OrionLayer-{ver}-x86_64.AppImage")
        argv = [os.path.join(work, "dl", "appimagetool"),
                "--appimage-extract-and-run", "--no-appstream", package,
                target]
        env = dict(os.environ, ARCH="x86_64")
    else:
        script = os.path.join(work, "stage", f"orionlayer-{ver}.iss")

        def win(path):
            return "Z:" + os.path.abspath(path).replace("/", "\\")

        with open(script, "w", encoding="utf-8") as f:
            f.write(ISS.format(version=ver, out=win(out),
                               package=win(package)))
        iscc = os.path.join(work, "wine-inno", "drive_c", "Inno", "ISCC.exe")
        argv = ["wine", iscc, "/Q", win(script)]
        env = dict(os.environ, WINEPREFIX=os.path.join(work, "wine-inno"),
                   WINEDEBUG="-all")
    rc = run(argv, env=env).returncode
    print(f"{system}: {'built in ' + out if rc == 0 else 'FAILED'}")
    return rc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("system", choices=("linux", "windows"))
    ap.add_argument("--work", required=True)
    a = ap.parse_args(argv)
    return build(a.system, os.path.abspath(os.path.expanduser(a.work)))


if __name__ == "__main__":
    sys.exit(main())
