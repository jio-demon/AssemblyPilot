from pathlib import Path
import shutil
import sys

base = Path(sys.base_prefix)
runtime = Path(sys.argv[1] if len(sys.argv)>1 else "dist")/"runtime"
runtime.mkdir(exist_ok=True, parents=True)
for pattern in ["python.exe", "python*.dll", "vcruntime*.dll", "LICENSE.txt"]:
    for source in base.glob(pattern):
        shutil.copy2(source, runtime)
ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.whl", "tests", "test",
                                "site-packages", "idlelib", "ensurepip", "tkinter", "wrenchroom*")
for source, destination in [(base/"DLLs", "DLLs"), (base/"Lib", "Lib"),
                            (Path(sys.prefix)/"Lib/site-packages", "packages"),
                            (Path("vendor/excel"), "packages")]:
    shutil.copytree(source, runtime/destination, dirs_exist_ok=True, ignore=ignore)
(runtime/"python314._pth").write_text(".\nDLLs\nLib\npackages\n../engine\n", encoding="ascii")
