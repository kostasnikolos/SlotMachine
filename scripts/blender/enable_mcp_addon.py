"""Enable the MCP for Blender add-on in the user preferences (run once after `uvx mcp-for-blender install-addon`).
  blender -b --python scripts/blender/enable_mcp_addon.py
Telemetry consent is left off."""
import bpy
import addon_utils

addon_utils.modules_refresh()
bpy.ops.preferences.addon_enable(module="blender_mcp")
prefs = bpy.context.preferences.addons["blender_mcp"].preferences
if hasattr(prefs, "telemetry_consent"):
    prefs.telemetry_consent = False
bpy.ops.wm.save_userpref()
print("ENABLED", "blender_mcp" in bpy.context.preferences.addons,
      "telemetry_consent", getattr(prefs, "telemetry_consent", None),
      "bind", getattr(prefs, "bind_address", None), "port", getattr(prefs, "port", None))
