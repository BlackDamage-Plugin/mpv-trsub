-- A short click edits the subtitle file as before. Holding previews precise
-- adjustments via mpv's sub-delay without repeatedly rewriting the file.
local Button = require('elements/Button')
local TrsubHoldButton = class(Button)

function TrsubHoldButton:new(id, props) return Class.new(self, id, props) end
function TrsubHoldButton:init(id, props)
    self.hold_delta = props.hold_delta
    Button.init(self, id, props)
end

function TrsubHoldButton:stop_hold()
    if self.hold_timer then self.hold_timer:kill() self.hold_timer = nil end
    if self.repeat_timer then self.repeat_timer:kill() self.repeat_timer = nil end
    if self.release_disposer then self.release_disposer() self.release_disposer = nil end
    self.pressed = false
end

function TrsubHoldButton:start_hold()
    if self.pressed or not self.is_clickable or not self.enabled then return end
    self.pressed, self.repeated = true, false
    self.release_disposer = cursor:on('primary_up', function()
        local click = self.pressed and not self.repeated and cursor:collides_with(self)
        self:stop_hold()
        if click then self:handle_cursor_click() end
    end)
    self.hold_timer = mp.add_timeout(0.4, function()
        if not self.pressed or self.destroyed or not self.enabled then self:stop_hold() return end
        self.repeated = true
        local function step()
            if not self.pressed or self.destroyed or not self.enabled then self:stop_hold() return end
            mp.commandv('add', 'sub-delay', tostring(self.hold_delta))
            mp.osd_message(string.format('Altyazı gecikmesi: %+.1f sn (geçici)', mp.get_property_number('sub-delay', 0)), 1)
        end
        step()
        self.repeat_timer = mp.add_periodic_timer(0.12, step)
    end)
end

function TrsubHoldButton:render()
    local ass = Button.render(self)
    if self:get_visibility() > 0 then
        cursor:zone('primary_down', self, function() self:start_hold() end)
        -- Sağ tık: trsub araç şeridini aç/kapat (README'de belgelenen davranış).
        -- Button sınıfı yalnızca sol tıkı bağladığı için burada açıkça bağlıyoruz.
        cursor:zone('secondary_click', self, function()
            if self.pressed then self:stop_hold() end
            mp.commandv('script-message', 'trsub-tools-open')
        end)
    end
    return ass
end

function TrsubHoldButton:destroy()
    self:stop_hold()
    Button.destroy(self)
end

return TrsubHoldButton
