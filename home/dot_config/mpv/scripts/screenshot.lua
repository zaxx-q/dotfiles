-- Take screenshots, copy to Wayland clipboard, and tag with xattr metadata.
-- For window screenshots under vo=x11, capture the true zoomed/panned viewport
-- with ImageMagick's import tool instead of mpv's distorted x11 output.
require("mp")

local function post_process(filename)
  if mp.get_property("platform") ~= "linux" then return end

  -- Copy to clipboard via wl-copy
  if os.getenv("XDG_SESSION_TYPE") == "wayland" then
    os.execute(('wl-copy -t text/uri-list %q'):format("file://" .. filename))
  else
    os.execute(('printf "file://%%s" %q | xclip -sel c -t text/uri-list'):format(filename))
  end

  -- Tag with xattr metadata
  local title = mp.get_property("media-title")
  if title == mp.get_property("filename") then
    title = mp.get_property("filename/no-ext")
  end
  local pos = mp.get_property_osd("time-pos/full")

  os.execute(("setfattr -n user.xdg.tags -v mpv %q"):format(filename))
  os.execute(("setfattr -n user.xdg.comment -v %q %q"):format(title .. " at " .. pos, filename))
end

local function screenshot(flag)
  return function()
    local result = mp.command_native({ "screenshot", flag })
    if not result or not result.filename then
      mp.osd_message("Screenshot failed")
      return
    end
    local filename = result.filename

    -- Is vo= set to x11 for a window capture?
    local window_id = flag == "window" and mp.get_property_number("window-id") or nil
    if window_id and window_id > 0 then
      -- Replace mpv's screenshot with the x11 window capture from ImageMagick's
      -- import tool so zooming, scaling, and panning are preserved.
      mp.command_native_async({
        name = "subprocess",
        args = {
          "import",
          "-window",
          string.format("%.0f", window_id),
          filename,
        },
        capture_stderr = true,
      }, function(success, cmd_result, err)
        if success and cmd_result.status == 0 then
          post_process(filename)
          mp.osd_message("Screenshot (" .. flag .. ") taken")
        else
          local error_message = err or (cmd_result and cmd_result.stderr) or "Unknown error"
          error_message = error_message:gsub("%s+$", "")

          print("Error:\n" .. error_message)
          mp.osd_message("Screenshot failed, check the console (` key) for details, aborting!", 3)
        end
      end)
      return
    end

    post_process(filename)
    mp.osd_message("Screenshot (" .. flag .. ") taken")
  end
end

mp.add_key_binding("s", "subs", screenshot("subtitles"))
mp.add_key_binding("S", "video", screenshot("video"))
mp.add_key_binding("Ctrl+s", "window", screenshot("window"))
