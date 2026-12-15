-- Example snippet for $XDG_CONFIG_HOME/hypr/hyprland.lua
-- Do NOT place this in $XDG_CONFIG_HOME/hypr/dms/windowrules.lua (DMS-managed file).
-- Reviewed against: /usr/share/hypr/stubs/hl.meta.lua (hl.window_rule).

-- Keep ONLY the dedicated Gemini Brave window in the hidden special workspace.
-- The backend launcher (P05) must start Brave with a dedicated class, e.g.:
--   brave --class=dms-visual-agent-gemini --user-data-dir=<dedicated profile> ...
-- "silent" prevents the special workspace from taking focus when the window opens.
hl.window_rule({
  match = { class = "^dms-visual-agent-gemini$" },
  workspace = "special:gemini silent",
})
