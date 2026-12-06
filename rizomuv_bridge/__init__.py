# <pep8-80 compliant>

"""RizomUV Bridge 5.3 - Blender <-> RizomUV UV round-trip bridge.

Original addon "RizomUV Bridge" by Matt Ashpole (koloved fork).
Adapted for Blender 5.3 and RizomUV 2025 by WorkBuddy.
"""

import bpy

bl_info = {  # pylint: disable=invalid-name
    "name": "RizomUV Bridge 5.3",
    "description": "Send meshes to RizomUV, unwrap/pack, and bring UVs back into Blender.",
    "author": "Matt Ashpole (original), WorkBuddy (5.3 adaptation)",
    "version": (5, 3, 1),
    "blender": (5, 0, 0),
    "location": "View3D > Sidebar > RizomUV",
    "wiki_url": "https://github.com/Senn666/RizomUV-Bridge-5.3",
    "tracker_url": "https://github.com/Senn666/RizomUV-Bridge-5.3/issues",
    "category": "UV"
}

from .preferences import RizomUVBridgeAddonPreferences
from .operators.file_operations import ExportToRizom, ImportFromRizom
from .ui.bridge_panel import RizomUVPanel, RizomUVSettingsPanel, \
    RizomUVPanelProperties

CLASSES = [
    RizomUVBridgeAddonPreferences,
    ExportToRizom,
    ImportFromRizom,
    RizomUVPanelProperties,
    RizomUVPanel,
    RizomUVSettingsPanel,
]


def register():
    """Register operators, panels and preferences."""
    # AddonPreferences.bl_idname must match the module name. As a legacy
    # addon that is "rizomuv_bridge"; as an extension it is bl_ext.<repo>.
    # Set it at runtime so both installation styles work.
    RizomUVBridgeAddonPreferences.bl_idname = __package__
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.RizomUVPanelProperties = bpy.props.PointerProperty(
        type=RizomUVPanelProperties)


def unregister():
    """Unregister in reverse order."""
    del bpy.types.WindowManager.RizomUVPanelProperties
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
