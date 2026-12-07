-- mpv auto-load entry point for the bundled uosc sources.
local mp = require "mp"
local utils = require "mp.utils"

local script_dir = mp.get_script_directory()
local uosc_dir = utils.join_path(script_dir, "uosc")
local sep = package.config:sub(1, 1)
local lua_path = utils.join_path(uosc_dir, "?.lua") .. ";" ..
    utils.join_path(uosc_dir, "?" .. sep .. "init.lua")
package.path = lua_path .. ";" .. package.path

dofile(utils.join_path(uosc_dir, "main.lua"))
