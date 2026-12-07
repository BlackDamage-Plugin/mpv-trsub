-- Run real uosc Button/TrsubToolsButton and cursor dispatcher with a minimal mpv shell.
Class = {}
function Class:new(...) local o = setmetatable({}, {__index=self}); o:init(...); return o end
function class(parent) return setmetatable({}, {__index=parent or Class}) end
function create_set(list) local out={} for _,v in ipairs(list) do out[v]=true end return out end
function itable_clear(t) for k in pairs(t) do t[k]=nil end end
function create_shortcut(key, modifiers) return {key=key, modifiers=modifiers} end
function point_collides_with(p, r) return p.x >= r.ax and p.x <= r.bx and p.y >= r.ay and p.y <= r.by end
CircularBuffer = {new=function() return {} end}
options = {autohide=false, text_border=0}
state = {radius=0, scale=1}
config = {opacity={controls=0}}
fg, bg = 'white', 'black'
function round(n) return math.floor(n+0.5) end
function request_render() end
local pending, bindings, commands = {}, {}, {}
mp = {
 add_timeout=function(_, f) pending[#pending+1]=f; return {kill=function() end, resume=function() end} end,
 observe_property=function() end,
 get_time=function() return 1 end,
 get_property_native=function(name) if name=='mouse-pos' then return {x=15,y=15,hover=true} end end,
 set_key_bindings=function(b, name) bindings[name]=b end,
 enable_key_bindings=function() end, disable_key_bindings=function() end,
 commandv=function(...) commands[#commands+1]={...} end,
}
Elements = {update_proximities=function() end, trigger=function() end, proximity_trigger=function() end}
local Element = class()
function Element:init(id, props)
 self.id=id; self.ax=10; self.ay=10; self.bx=40; self.by=40
 self.proximity_raw=0; self.visibility=1
end
function Element:get_visibility() return self.visibility end
package.preload['elements/Element'] = function() return Element end
assdraw = {ass_new=function() return {rect=function() end, icon=function() end, tooltip=function() end} end}
cursor = require('lib/cursor')
local T = require('elements/TrsubToolsButton')
local button = T:new('control', {icon='sync', on_click=function() mp.commandv('script-message','trsub-sync-toggle') end,
 on_right_click=function() mp.commandv('script-message','trsub-tools-open') end})
button.font_size=20
cursor.x, cursor.y = 15.5, 15.5
cursor.hidden, cursor.first_real_mouse_move_received = false, true
assert(button:render() ~= nil, 'button ASS was discarded')
cursor:decide_keybinds()
assert(cursor.binding_levels.mbtn_right > 0, 'right-click binding not enabled')
local right = bindings.mbtn_right[1]
right[3](); right[2]() -- actual mpv binding down/up, not direct button invocation
assert(#commands==0, 'must defer click callback')
pending[#pending]()
assert(#commands==1 and commands[1][2]=='trsub-tools-open', 'right click failed')
local primary = bindings.mbtn_left[1]
primary[3](); primary[2](); pending[#pending]()
assert(#commands==2 and commands[2][2]=='trsub-sync-toggle', 'left click failed')
cursor:clear_zones(); button.visibility=0
assert(button:render()==nil and #cursor.zones==0, 'hidden button must not capture click')
print('✓ real uosc button + cursor down/up right/left dispatch')
-- Exercise uosc's real Menu activation + command-menu callback forwarding.
function itable_join(...) local t={} for _, a in ipairs({...}) do for _,v in ipairs(a) do t[#t+1]=v end end return t end
function table_assign_props(dst, src, keys) for _,k in ipairs(keys) do dst[k]=src[k] end return dst end
utils = {format_json=function(event) return event end}
local MenuClass = require('elements/Menu')
Menu = MenuClass
function MenuClass:open(data, cb)
 local m={root=data, callback=cb, current={id='Diğer işlemler', items=data.items, selected_index=1}}
 setmetatable(m, {__index=MenuClass})
 return m
end
dofile(UOSC_DIR .. '/lib/menus.lua')
local rows = {
 {value='verify',actions={{name='run'}}}, {value='research',actions={{name='run'}}},
 {value='extract_embedded',actions={{name='run'}}}, {value='tools_bar',actions={{name='open_tools'}}},
 {value='toggle_mt',actions={{name='toggle_mt'}}}, {value='open_log',actions={{name='open_log'}}},
 {value='open_subs_folder',actions={{name='open_folder'}}},
}
local m = open_command_menu({callback={'trsub','uosc-cb'}, items=rows})
for i, row in ipairs(rows) do
 m.current.selected_index=i; m.current.action_index=1
 m:activate_selected_item({modifiers=nil}, true)
 local cmd=commands[#commands]
 assert(cmd[1]=='script-message-to' and cmd[2]=='trsub' and cmd[3]=='uosc-cb', 'bad callback route')
 assert(cmd[4].type=='activate' and cmd[4].value==row.value and cmd[4].action==row.actions[1].name, 'bad action event')
end
print('✓ real uosc menu action callback payload and routing')
