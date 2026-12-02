-- Slide-stop presentation controller for mpv.
-- Auto-activates for videos carrying metadata `slide_stops=1` (or `comment=slide-stops`),
-- and can be toggled manually on any chaptered video with Alt+s.

local mp = require("mp")

local active = false
local accel_enabled = true
local stops = {}
local target_stop = nil
local start_pos = nil
local wait_reset = false
local saved_speed = nil
local timer = nil

local MAX_BOOST = 2.0 -- peak speed up to 3.0x (1.0 + MAX_BOOST), never below 1.0x

local function stop_timer()
	if timer then
		timer:kill()
		timer = nil
	end
end

local function restore_speed()
	if saved_speed ~= nil then
		mp.set_property_number("speed", saved_speed)
		saved_speed = nil
	end
end

local function clear_target()
	target_stop = nil
	start_pos = nil
	wait_reset = false
	stop_timer()
	restore_speed()
end

local function extract_stops()
	local chapters = mp.get_property_native("chapter-list") or {}
	local out = {}
	for _, ch in ipairs(chapters) do
		if ch.time and ch.time > 0.05 then
			table.insert(out, ch.time)
		end
	end
	table.sort(out)
	return out
end

local function has_slide_stops_metadata()
	local meta = mp.get_property_native("metadata") or {}
	for k, v in pairs(meta) do
		local lk = tostring(k):lower()
		local lv = tostring(v):lower()
		if (lk == "slide_stops" and (lv == "1" or lv == "true"))
			or (lk == "comment" and lv == "slide-stops") then
			return true
		end
	end
	return false
end

local function finish_at_stop(stop_t)
	mp.set_property_bool("pause", true)
	clear_target()
	local pos = mp.get_property_number("time-pos")
	if pos and math.abs(pos - stop_t) > 0.03 then
		mp.commandv("seek", string.format("%.3f", stop_t), "absolute+exact")
	end
end

local function update_accel_speed(pos)
	if not accel_enabled or not start_pos or not target_stop then
		return
	end
	local span = target_stop - start_pos
	if span <= 0.4 then
		mp.set_property_number("speed", 1.0)
		return
	end
	local u = (pos - start_pos) / span
	if u < 0 then
		u = 0
	elseif u > 1 then
		u = 1
	end
	-- Smooth bell curve anchored at 1.0x: speeds up above 1.0x in the middle,
	-- eases back down to 1.0x only as it approaches the stop (never < 1.0x).
	local boost = math.min(MAX_BOOST, span * 0.28)
	local bell = (1.0 - math.cos(2.0 * math.pi * u)) * 0.5
	local spd = math.max(1.0, 1.0 + boost * bell)
	mp.set_property_number("speed", spd)
end

local function check_target()
	if not target_stop then
		stop_timer()
		return
	end
	local pos = mp.get_property_number("time-pos")
	if not pos then
		return
	end
	if wait_reset then
		if pos > target_stop - 0.1 then
			return
		end
		wait_reset = false
		start_pos = math.min(pos, 0.05)
	end
	if pos >= target_stop - 0.015 then
		finish_at_stop(target_stop)
		return
	end
	update_accel_speed(pos)
end

local function go_to_stop(stop_t, from_t, after_reset)
	if saved_speed == nil then
		saved_speed = mp.get_property_number("speed", 1.0)
	end
	target_stop = stop_t
	start_pos = from_t
	wait_reset = after_reset or false
	stop_timer()
	mp.set_property_number("speed", 1.0)
	timer = mp.add_periodic_timer(0.02, check_target)
	mp.set_property_bool("pause", false)
end

local function step_forward()
	if not active or #stops == 0 then
		return
	end
	if target_stop then
		finish_at_stop(target_stop)
		return
	end
	local t = mp.get_property_number("time-pos", 0)
	local next_s = nil
	for _, s in ipairs(stops) do
		if s > t + 0.05 then
			next_s = s
			break
		end
	end
	if next_s then
		go_to_stop(next_s, t, false)
	else
		mp.commandv("seek", "0", "absolute+exact")
		go_to_stop(stops[1], 0.0, true)
	end
end

local function step_backward()
	if not active or #stops == 0 then
		return
	end
	clear_target()
	local t = mp.get_property_number("time-pos", 0)
	local prev_s = nil
	for _, s in ipairs(stops) do
		if s < t - 0.3 then
			prev_s = s
		else
			break
		end
	end
	if prev_s then
		mp.set_property_bool("pause", true)
		mp.commandv("seek", string.format("%.3f", prev_s), "absolute+exact")
	else
		mp.commandv("seek", "0", "absolute+exact")
		go_to_stop(stops[1], 0.0, true)
	end
end

local BINDINGS = {
	{ "RIGHT", "slide-stops-next-right", step_forward },
	{ "DOWN", "slide-stops-next-down", step_forward },
	{ "PGDWN", "slide-stops-next-pgdn", step_forward },
	{ "KP_RIGHT", "slide-stops-next-kpright", step_forward },
	{ "LEFT", "slide-stops-prev-left", step_backward },
	{ "UP", "slide-stops-prev-up", step_backward },
	{ "PGUP", "slide-stops-prev-pgup", step_backward },
	{ "KP_LEFT", "slide-stops-prev-kpleft", step_backward },
}

local function set_uosc_pause_indicator(hidden)
	mp.commandv(
		"script-message-to",
		"uosc",
		"disable-elements",
		"slide-stops",
		hidden and "pause_indicator" or ""
	)
end

local function disable_slide_mode(quiet)
	clear_target()
	if active then
		for _, b in ipairs(BINDINGS) do
			mp.remove_key_binding(b[2])
		end
		active = false
		set_uosc_pause_indicator(false)
		if not quiet then
			mp.osd_message("Slide mode: OFF", 1.8)
		end
	end
end

local function enable_slide_mode(quiet)
	stops = extract_stops()
	if #stops == 0 then
		if not quiet then
			mp.osd_message("No slide stops/chapters in file", 2.0)
		end
		return false
	end
	if not active then
		for _, b in ipairs(BINDINGS) do
			mp.add_forced_key_binding(b[1], b[2], b[3])
		end
		active = true
		set_uosc_pause_indicator(true)
	end
	if not quiet then
		mp.osd_message(string.format("Slide mode: ON (%d stops · ←/→ step, Alt+S toggle)", #stops), 2.5)
	end
	return true
end

mp.observe_property("pause", "bool", function(_, paused)
	if paused and target_stop then
		clear_target()
	end
end)

mp.register_event("file-loaded", function()
	clear_target()
	if has_slide_stops_metadata() then
		if enable_slide_mode(false) then
			local pos = mp.get_property_number("time-pos", 0)
			mp.set_property_bool("pause", true)
			if pos < 0.5 then
				mp.commandv("seek", string.format("%.3f", stops[1]), "absolute+exact")
			end
		end
	else
		disable_slide_mode(true)
	end
end)

mp.register_event("end-file", function()
	disable_slide_mode(true)
end)

mp.add_key_binding("Alt+s", "toggle-slide-stops", function()
	if active then
		disable_slide_mode(false)
	else
		enable_slide_mode(false)
	end
end)

mp.add_key_binding("Alt+a", "toggle-slide-accel", function()
	accel_enabled = not accel_enabled
	if not accel_enabled and target_stop then
		mp.set_property_number("speed", 1.0)
	end
	mp.osd_message("Slide acceleration: " .. (accel_enabled and "ON" or "OFF"), 1.8)
end)
