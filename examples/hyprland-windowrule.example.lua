-- Example snippet for ~/.config/hypr/hyprland.lua
-- Do NOT place this in ~/.config/hypr/dms/windowrules.lua (DMS-managed file).

-- Keep the dedicated Gemini Brave window in the hidden special workspace.
-- Adjust matcher/class according to your local Hyprland/Brave setup.
hl.window_rule({
  match = { class = "brave-browser" },
  workspace = "special:gemini silent",
})
