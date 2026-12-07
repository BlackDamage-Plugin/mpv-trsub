-- trsub: alt kontrol çubuğundaki "araç şeridi" butonu.
--
-- Neden ayrı bir eleman?
-- uosc'nin normal Button'ı yalnızca `primary_click` (sol tık) bölgesi kurar.
-- Bizim istediğimiz davranış: SOL tık = otomatik eşitle (mevcut trsub/sync),
-- SAĞ tık = imlecin üstünde araç panelini aç. Bu yüzden Button'ı genişletip
-- `secondary_click` bölgesini de ekliyoruz.

local Button = require('elements/Button')

---@class TrsubToolsButton : Button
local TrsubToolsButton = class(Button)

---@param id string
---@param props table
function TrsubToolsButton:new(id, props) return Class.new(self, id, props) --[[@as TrsubToolsButton]] end

---@param id string
---@param props table
function TrsubToolsButton:init(id, props)
	Button.init(self, id, props)
	self.on_right_click = props.on_right_click
	-- sağ tık bölgesi de tıklanabilir olmalı, yoksa uosc olayı yutar
	self.right_click_started = false
end

function TrsubToolsButton:handle_cursor_right_click()
	if not self.on_right_click or not self.is_clickable then return end
	-- Button ile aynı sebep: olay dağıtımı sürerken menü/overlay eklemek
	-- yarış koşulu yaratır, bir sonraki tike ertele.
	mp.add_timeout(0.01, self.on_right_click)
end

function TrsubToolsButton:render()
	-- KRİTİK: uosc'nin ana render döngüsü `local result = element:render()`
	-- deyip yalnızca DÖNEN ass nesnesini ekrana basıyor. Bu değer
	-- döndürülmezse buton hiç çizilmez (v1.2.6'ya kadar olan durum buydu).
	local ass = Button.render(self)

	if self:get_visibility() <= 0 then return ass end

	-- Sağ tık bölgesi: butonun tamamı. primary_click ile aynı hitbox.
	cursor:zone('secondary_click', self, function()
		self:handle_cursor_right_click()
	end)

	return ass
end

return TrsubToolsButton
