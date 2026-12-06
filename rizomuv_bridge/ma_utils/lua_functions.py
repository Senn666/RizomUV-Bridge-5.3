# <pep8-80 compliant>

"""LUA Script functions for RizomUV operations."""

import tempfile
import os
import bpy

TEMP_PATH = os.path.join(tempfile.gettempdir(), "rizom_temp.fbx").replace("\\", "/")

# lua_scripts sits next to the ma_utils package inside the addon root.
_ADDON_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SCRIPTS_DIR = os.path.join(_ADDON_ROOT, "lua_scripts")


def _props():
    """Fetch the panel properties from the current window manager."""
    wm = bpy.context.window_manager
    return wm.RizomUVPanelProperties


def script_paths(key):
    """Return the path of the specified bundled LUA script."""
    scripts_dic = {
        'EDIT_UV': "blank.lua",
        'SHARP_EDGES': "sharp_edge_algorithm.lua",
        'MOSAIC': "mosaic_algorithm.lua",
        'CONSTRUCT': "py_construct.lua",
    }
    return os.path.join(_SCRIPTS_DIR, scripts_dic[key])


def script_strings():
    """Strings used to construct LUA scripts."""
    props = _props()

    shell_padding = ("ZomIslandGroups({Mode='SetGroupsProperties',"
                     " WorkingSet='Visible', MergingPolicy=8322,"
                     " GroupPaths={ 'RootGroup' },"
                     " Properties={Pack={SpacingSize="
                     + str(props.shell_pad / max(props.map_res, 1)) + "}}})")

    tile_padding = ("ZomIslandGroups({Mode='SetGroupsProperties',"
                    " WorkingSet='Visible', MergingPolicy=8322,"
                    " GroupPaths={ 'RootGroup' },"
                    " Properties={Pack={MarginSize="
                    + str(props.shell_pad / max(props.map_res, 1)) + "}}})")

    map_res = ("ZomSet({Path='Prefs.PackOptions.MapResolution',"
               " Value=" + str(props.map_res) + "})")

    orient_step = ("ZomIslandGroups"
                   "({Mode='SetGroupsProperties', WorkingSet='Visible',"
                   " MergingPolicy=8322, GroupPaths={ 'RootGroup' },"
                   " Properties={Pack={Rotate={Step="
                   + str(props.orient_step) + "}}}})")

    preorient = ("ZomIslandGroups({Mode='SetGroupsProperties',"
                 " WorkingSet='Visible', MergingPolicy=8322, GroupPaths="
                 "{ 'RootGroup' }, Properties={Pack={Rotate={Mode="
                 + props.init_orient + "}}}})")

    image = ""
    valid_extensions = (".tiff", ".png", ".jpg", ".tga", ".bmp")
    if props.image_path and props.image_path.lower().endswith(valid_extensions):
        image_path = props.image_path.replace("\\", "/")
        image = 'ZomLoadUserTexture("' + image_path + '")'

    return [shell_padding, tile_padding, map_res, orient_step, preorient,
            image]


def save_file():
    """LUA script to overwrite the imported fbx file."""
    return ("ZomSave({File={Path=" + '"' + TEMP_PATH + '"' + ","
            "UVWProps=true, FBX={UseUVSetNames=true}},"
            " __UpdateUIObjFileName=true})")


def write_script():
    """Construct the final LUA script to be loaded on startup.

    Returns a path with forward slashes (RizomUV is cross-platform).
    """
    props = _props()
    strings = script_strings()
    save = save_file()

    with open(script_paths(props.script_run), "r", encoding="utf-8") as f:
        preset_content = f.read()

    # Write the generated script into the temp dir instead of the addon
    # folder: extension directories may be read-only after installation.
    final_script = os.path.join(tempfile.gettempdir(),
                                "rizom_bridge_startup.lua").replace("\\", "/")
    with open(final_script, "w", encoding="utf-8") as f:
        for string in strings:
            if string:
                f.write(string + "\n")
        f.write(preset_content + "\n")
        f.write(save + "\n")

    return final_script
