-- Example for $XDG_CONFIG_HOME/hypr/dms/asistente.lua
-- DMS may regenerate binds.lua, binds-user.lua, windowrules.lua and colors.lua
-- on updates. Keep personal Hyprland/DMS customizations in this separate file
-- and load it from $XDG_CONFIG_HOME/hypr/hyprland.lua with:
--
--   require("dms.asistente")
--
-- Reviewed against Hyprland 0.57.2:
-- /usr/share/hypr/hyprland.lua and /usr/share/hypr/stubs/hl.meta.lua
-- (hl.bind, hl.dsp.workspace.toggle_special, hl.window_rule).

-- Toggle the hidden Gemini special workspace without touching workspaces 1-9.
-- Check for conflicts with your existing binds before installing.
hl.bind("SUPER + CTRL + 0", hl.dsp.workspace.toggle_special("gemini"))

-- Keep ONLY the dedicated Gemini Brave window in the hidden special workspace.
-- The backend launcher (P05) must start Brave with a dedicated class, e.g.:
--   brave --class=dms-visual-agent-gemini --user-data-dir=<dedicated profile> ...
-- "silent" prevents the special workspace from taking focus when the window opens.
hl.window_rule({
  match = { class = "^dms-visual-agent-gemini$" },
  workspace = "special:gemini silent",
})
