"""Addon user preferences in addon menu."""

import os
import glob
import bpy


def _detect_rizomuv():
    """Return the newest installed RizomUV executable, or a sane default."""
    roots = [r"D:\SOFTWARE", r"C:\Program Files\Rizom Lab",
             r"C:\Program Files (x86)\Rizom Lab", r"C:\Program Files"]
    candidates = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for exe in glob.glob(os.path.join(root, "**", "rizomuv.exe"),
                             recursive=True):
            candidates.append(exe)
    if candidates:
        def version_key(path):
            digits = [int(t) for t in os.path.basename(
                os.path.dirname(path)).split() if t.isdigit()]
            return (digits, path)
        return max(candidates, key=version_key)
    return r"D:\SOFTWARE\RizomUV 2025.0\rizomuv.exe"


class RizomUVBridgeAddonPreferences(bpy.types.AddonPreferences):
    """Addon user settings."""

    # Rewritten at register() to the real package name.
    bl_idname = "rizomuv_bridge"

    rizomuv_path: bpy.props.StringProperty(
        name="Rizom Path",
        description="Full path to rizomuv.exe",
        subtype='FILE_PATH',
        default=_detect_rizomuv(),
    )

    def draw(self, context):  # pylint: disable=unused-argument
        """Draw UI."""
        layout = self.layout
        layout.label(text="RizomUV executable (uncheck Relative Path when browsing):")
        row = layout.row()
        row.prop(self, "rizomuv_path")
