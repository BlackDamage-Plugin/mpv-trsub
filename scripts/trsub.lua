-- Loader shim: mpv auto-loads scripts directly under scripts/, while trsub's
-- implementation and backend are kept together in scripts/trsub/.
local mp = require "mp"
local utils = require "mp.utils"
local path = utils.join_path(mp.get_script_directory(), "trsub/main.lua")
dofile(path)
