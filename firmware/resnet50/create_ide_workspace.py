"""Create the Vitis 2023.2 IDE workspace (platform + app) for this folder.

Usage: vitis -s create_ide_workspace.py
"""

import os
import vitis

root = os.path.dirname(os.path.abspath(__file__))
workspace = os.path.join(root, "ide_workspace")
repo = os.path.dirname(os.path.dirname(root))
xsa = os.environ.get("FYP_XSA", os.path.join(repo, "hardware", "build", "ddr2_soc", "design_1_wrapper.xsa"))
common = os.path.join(repo, "firmware", "common")
src = os.path.join(root, "src")

client = vitis.create_client()
client.set_workspace(workspace)

platform = client.create_platform_component(name="resnet50_platform", hw=xsa, os="standalone", cpu="microblaze_0")
domain = platform.get_domain("standalone_microblaze_0")
domain.set_config("os", "standalone_stdin", "axi_uartlite_0")
domain.set_config("os", "standalone_stdout", "axi_uartlite_0")
platform.build()

app = client.create_app_component(name="resnet50_app", platform=client.get_platform("resnet50_platform"),
                                  domain="standalone_microblaze_0", template="empty_application")
app.import_files(from_loc=src, files=sorted(os.listdir(src)), dest_dir_in_cmp="src")
# The IDE app keeps one flat src/ folder, as in the original project.
for shared in (os.path.join(common, "ddr2_multipass"), common):
    files = sorted(f for f in os.listdir(shared) if os.path.isfile(os.path.join(shared, f)) and f != "README.md")
    app.import_files(from_loc=shared, files=files, dest_dir_in_cmp="src")
app.set_app_config(key="USER_LINKER_SCRIPT", values=os.path.join(app.component_location, "src", "lscript.ld"))
app.set_app_config(key="USER_LINK_LIBRARIES", values="m")
app.set_app_config(key="USER_COMPILE_OTHER_FLAGS", values="-std=gnu11")
# The default -O0 build does not fit the 128 KB MicroBlaze local memory.
app.set_app_config(key="USER_COMPILE_OPTIMIZATION_LEVEL", values="-Os")
app.build()
vitis.dispose()
